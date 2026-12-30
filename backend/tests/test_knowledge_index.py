"""索引故障、重建、权限、模型变更与历史数据迁移回归。"""
import unittest
import uuid
from unittest.mock import AsyncMock, Mock, PropertyMock, patch

from sqlalchemy import select, text

import test_generation_tasks
from app.agents.services.rag_service import rag_service, llm_service
from app.config import settings
from app.entity.db import DBKnowledgeDocument, DBKnowledgeChunk, DBPersonalLibrary, DBPersonalLibraryDocument, DBPersonalLibraryChunk, DBUser
from app.routers import knowledge_router
from app.services.minio_service import minio_service
from app.services.knowledge_index import embedding_signature, index_state
from app.services.schema_migrations import upgrade_schema


class KnowledgeIndexTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests('test_concurrent_submissions_share_one_active_task')
        await self.case.asyncSetUp()
        self.case.client._transport.app.include_router(knowledge_router.router)
        self.vector = [1.0] + [0.0] * (settings.EMBEDDING_DIMENSIONS - 1)

    async def asyncTearDown(self):
        await self.case.asyncTearDown()

    async def make_system_document(self, partial=False):
        async with self.case.factory() as db:
            document = DBKnowledgeDocument(filename='synthetic.txt', file_path='synthetic.txt')
            db.add(document)
            await db.flush()
            results = [self.vector, RuntimeError('synthetic embedding failure')] if partial else [self.vector, self.vector]
            with patch.object(rag_service, 'split_text', return_value=['first chunk', 'second chunk']), \
                 patch.object(rag_service, '_get_embedding', AsyncMock(side_effect=results)):
                await rag_service.add_system_document(db, str(document.id), 'synthetic')
            await db.commit()
            return document

    async def test_upload_reports_partial_index_and_owner_can_resume(self):
        async with self.case.factory() as db:
            user = await db.get(DBUser, self.case.user.id)
            user.is_admin = True
            await db.commit()
        with patch.object(type(minio_service), 'available', new_callable=PropertyMock, return_value=True), \
             patch.object(minio_service, 'upload_file', Mock()), \
             patch.object(knowledge_router.file_parser_service, 'parse_file', AsyncMock(return_value='synthetic text')), \
             patch.object(rag_service, 'split_text', return_value=['first chunk', 'second chunk']), \
             patch.object(rag_service, '_get_embedding', AsyncMock(side_effect=[self.vector, RuntimeError('synthetic')])):
            response = await self.case.client.post('/api/knowledge/system/upload', headers=self.case.headers,
                files={'file': ('synthetic.txt', b'synthetic text', 'text/plain')})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data['index_status'], 'failed')
        self.assertEqual(data['chunk_count'], 2)
        self.assertEqual(data['indexed_chunk_count'], 1)
        self.assertIn('未完成', data['message'])
        async with self.case.factory() as db:
            chunks = (await db.scalars(select(DBKnowledgeChunk).order_by(DBKnowledgeChunk.chunk_index))).all()
            self.assertEqual([chunk.content for chunk in chunks], ['first chunk', 'second chunk'])
        with patch.object(rag_service, '_get_embedding', AsyncMock(return_value=self.vector)) as embedding:
            rebuilt = await self.case.client.post(f"/api/knowledge/system/{data['doc_id']}/reindex", headers=self.case.headers)
            embedding.assert_awaited_once_with('second chunk')
        self.assertEqual(rebuilt.json()['index_status'], 'ready')
        self.assertEqual(rebuilt.json()['indexed_chunk_count'], 2)

    async def test_incomplete_documents_are_excluded_from_retrieval(self):
        await self.make_system_document(partial=True)
        with patch.object(rag_service, '_get_embedding', AsyncMock(return_value=self.vector)):
            async with self.case.factory() as db:
                self.assertEqual(await rag_service.search_system(db, 'synthetic'), [])

    async def test_model_change_requires_complete_rebuild(self):
        document = await self.make_system_document()
        with patch.object(settings, 'EMBEDDING_MODEL', 'synthetic-new-model'), \
             patch.object(rag_service, '_get_embedding', AsyncMock(return_value=self.vector)) as embedding:
            self.assertEqual(index_state(document)['index_status'], 'needs_rebuild')
            async with self.case.factory() as db:
                self.assertEqual(await rag_service.search_system(db, 'synthetic'), [])
                embedding.reset_mock()
                stored = await db.get(DBKnowledgeDocument, document.id)
                await rag_service.reindex_document(db, stored, DBKnowledgeChunk)
                self.assertEqual(embedding.await_count, 2)
                self.assertEqual(stored.embedding_model, embedding_signature())
                self.assertEqual(stored.index_status, 'ready')
                self.assertEqual(len(await rag_service.search_system(db, 'synthetic')), 2)

    async def test_rebuild_requires_admin_or_document_owner(self):
        document = await self.make_system_document()
        system = await self.case.client.post(f'/api/knowledge/system/{document.id}/reindex', headers=self.case.headers)
        self.assertEqual(system.status_code, 403)
        async with self.case.factory() as db:
            library = DBPersonalLibrary(user_id=self.case.other_user.id, name='synthetic private')
            db.add(library)
            await db.flush()
            personal = DBPersonalLibraryDocument(library_id=library.id, user_id=self.case.other_user.id,
                filename='synthetic.txt', file_path='synthetic.txt')
            db.add(personal)
            await db.commit()
        foreign = await self.case.client.post(f'/api/knowledge/personal/documents/{personal.id}/reindex', headers=self.case.headers)
        self.assertEqual(foreign.status_code, 404)

    async def test_personal_document_can_rebuild_from_saved_text(self):
        async with self.case.factory() as db:
            library = DBPersonalLibrary(user_id=self.case.user.id, name='synthetic personal')
            db.add(library)
            await db.flush()
            document = DBPersonalLibraryDocument(library_id=library.id, user_id=self.case.user.id,
                filename='synthetic.txt', file_path='synthetic.txt')
            db.add(document)
            await db.flush()
            with patch.object(rag_service, '_get_embedding', AsyncMock(side_effect=RuntimeError('synthetic'))):
                await rag_service.add_personal_document(db, str(document.id), 'saved text')
            await db.commit()
        with patch.object(rag_service, '_get_embedding', AsyncMock(return_value=self.vector)):
            response = await self.case.client.post(f'/api/knowledge/personal/documents/{document.id}/reindex', headers=self.case.headers)
        self.assertEqual(response.json()['index_status'], 'ready')

    async def test_invalid_embedding_dimension_and_values_are_rejected(self):
        invalid = [[1.0], [float('nan')] * settings.EMBEDDING_DIMENSIONS, [0.0] * settings.EMBEDDING_DIMENSIONS]
        for vector in invalid:
            with patch.object(llm_service, 'get_embedding', AsyncMock(return_value=vector)):
                with self.assertRaises(ValueError):
                    await rag_service._get_embedding('synthetic')

    async def test_migration_identifies_incomplete_legacy_vectors(self):
        document = await self.make_system_document(partial=True)
        async with self.case.engine.begin() as connection:
            self.assertEqual(await connection.scalar(text('SELECT current_schema()')), self.case.schema)
            for table in ('knowledge_documents', 'personal_library_documents'):
                await connection.execute(text(f'ALTER TABLE {table} DROP COLUMN indexed_chunk_count, DROP COLUMN index_status, DROP COLUMN index_error, DROP COLUMN embedding_model'))
            await connection.run_sync(upgrade_schema)
            await connection.run_sync(upgrade_schema)
        async with self.case.factory() as db:
            stored = await db.get(DBKnowledgeDocument, document.id)
            self.assertEqual(stored.index_status, 'failed')
            self.assertEqual(stored.indexed_chunk_count, 1)
            self.assertEqual(stored.chunk_count, 2)
