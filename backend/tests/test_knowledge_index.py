"""索引故障、重建、权限、模型变更与历史数据迁移回归。"""
import asyncio
import unittest
import uuid
from unittest.mock import AsyncMock, Mock, PropertyMock, patch

from sqlalchemy import select, text

import test_generation_tasks
from app.agents.services.rag_service import rag_service, llm_service
from app.config import settings
from app.entity.db import DBKnowledgeDocument, DBPersonalLibrary, DBPersonalLibraryDocument, DBUser
from app.routers import knowledge_router
from app.services.minio_service import minio_service
from app.services import knowledge_index
from app.services.embedding_model import embedding_signature
from app.services.knowledge_index import add_document_text, index_next_document, index_state, queue_index
from app.services.schema_migrations import upgrade_schema


class KnowledgeIndexTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests('test_concurrent_submissions_share_one_active_task')
        await self.case.asyncSetUp()
        self.case.client._transport.app.include_router(knowledge_router.router)
        self.factory_patch = patch.object(knowledge_index, 'AsyncSessionLocal', self.case.factory)
        self.factory_patch.start()
        rag_service._query_cache.clear()
        self.vector = [1.0] + [0.0] * (settings.EMBEDDING_DIMENSIONS - 1)

    async def asyncTearDown(self):
        self.factory_patch.stop()
        await self.case.asyncTearDown()

    def embeddings(self, failing=()):
        """模拟向量接口；包含 failing 中文本的请求整体失败。"""
        async def embed(texts):
            if any(text in failing for text in texts):
                raise RuntimeError('synthetic embedding failure')
            return [self.vector for _ in texts]
        return patch.object(llm_service, 'get_embeddings', AsyncMock(side_effect=embed))

    async def make_system_document(self, partial=False, chunks=('first chunk', 'second chunk')):
        async with self.case.factory() as db:
            document = DBKnowledgeDocument(filename='synthetic.txt', file_path='synthetic.txt')
            db.add(document)
            await db.flush()
            with patch.object(rag_service, 'split_text', return_value=list(chunks)):
                await add_document_text(db, document, 'synthetic', {})
            await db.commit()
        with self.embeddings(failing=('second chunk',) if partial else ()):
            self.assertTrue(await index_next_document())
        return await self.stored(document.id)

    async def stored(self, document_id):
        async with self.case.factory() as db:
            return await db.get(DBKnowledgeDocument, document_id)

    async def test_upload_is_indexed_in_background_and_owner_can_resume(self):
        async with self.case.factory() as db:
            user = await db.get(DBUser, self.case.user.id)
            user.is_admin = True
            await db.commit()
        with patch.object(type(minio_service), 'available', new_callable=PropertyMock, return_value=True), \
             patch.object(minio_service, 'upload_file', Mock()), \
             patch.object(knowledge_router.file_parser_service, 'parse_file', AsyncMock(return_value='synthetic text')), \
             patch.object(rag_service, 'split_text', return_value=['first chunk', 'second chunk']), \
             self.embeddings() as embed:
            response = await self.case.client.post('/api/knowledge/system/upload', headers=self.case.headers,
                files={'file': ('synthetic.txt', b'synthetic text', 'text/plain')})
            embed.assert_not_called()
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual((data['index_status'], data['chunk_count'], data['indexed_chunk_count']), ('pending', 2, 0))
        with self.embeddings(failing=('second chunk',)):
            await index_next_document()
        document = await self.stored(uuid.UUID(data['doc_id']))
        self.assertEqual((document.index_status, document.indexed_chunk_count), ('failed', 1))
        rebuilt = await self.case.client.post(f"/api/knowledge/system/{data['doc_id']}/reindex", headers=self.case.headers)
        self.assertEqual((rebuilt.json()['index_status'], rebuilt.json()['indexed_chunk_count']), ('pending', 1))
        with self.embeddings() as embed:
            await index_next_document()
            embed.assert_awaited_once_with(['second chunk'])  # 已有的向量不重复生成
            self.assertFalse(await index_next_document())
        self.assertEqual((await self.stored(document.id)).index_status, 'ready')

    async def test_large_document_is_committed_in_batches_and_resumes(self):
        chunks = [f'chunk {index}' for index in range(25)]
        async with self.case.factory() as db:
            document = DBKnowledgeDocument(filename='synthetic.txt', file_path='synthetic.txt')
            db.add(document)
            await db.flush()
            with patch.object(rag_service, 'split_text', return_value=chunks):
                await add_document_text(db, document, 'synthetic', {})
            await db.commit()
        calls = []

        async def interrupted(texts):
            if calls:
                raise asyncio.CancelledError()
            calls.append(texts)
            return [self.vector for _ in texts]

        with patch.object(llm_service, 'get_embeddings', interrupted), self.assertRaises(asyncio.CancelledError):
            await index_next_document()
        stored = await self.stored(document.id)
        self.assertEqual((stored.index_status, stored.indexed_chunk_count), ('pending', 10))
        with self.embeddings() as embed:
            await asyncio.gather(index_next_document(), index_next_document())
            embedded = [text for call in embed.await_args_list for text in call.args[0]]
        self.assertEqual(sorted(embedded), sorted(chunks[10:]))
        self.assertEqual((await self.stored(document.id)).index_status, 'ready')

    async def test_unavailable_service_stops_early(self):
        with self.embeddings(failing=[f'chunk {i}' for i in range(30)]) as embed:
            async with self.case.factory() as db:
                document = DBKnowledgeDocument(filename='synthetic.txt', file_path='synthetic.txt')
                db.add(document)
                await db.flush()
                with patch.object(rag_service, 'split_text', return_value=[f'chunk {i}' for i in range(30)]):
                    await add_document_text(db, document, 'synthetic', {})
                await db.commit()
            await index_next_document()
            self.assertEqual(embed.await_count, 3)
        stored = await self.stored(document.id)
        self.assertEqual(stored.index_status, 'failed')
        self.assertIn('0/30', stored.index_error)

    async def test_incomplete_documents_are_excluded_from_retrieval(self):
        await self.make_system_document(partial=True)
        with self.embeddings():
            async with self.case.factory() as db:
                self.assertEqual(await rag_service.search_system(db, 'synthetic'), [])

    async def test_one_query_is_embedded_once_across_sources(self):
        await self.make_system_document()
        with self.embeddings() as embed:
            async with self.case.factory() as db:
                await rag_service.search(db, 'synthetic', user_id=str(self.case.user.id))
                await rag_service.search_session_memory(db, str(self.case.session.id), 'synthetic')
                await rag_service.search_cross_session_memory(db, str(self.case.user.id), 'synthetic')
            embed.assert_awaited_once_with(['synthetic'])

    async def test_model_change_requires_complete_rebuild(self):
        document = await self.make_system_document()
        with patch.object(settings, 'EMBEDDING_MODEL', 'synthetic-new-model'), self.embeddings() as embed:
            self.assertEqual(index_state(document)['index_status'], 'needs_rebuild')
            async with self.case.factory() as db:
                self.assertEqual(await rag_service.search_system(db, 'synthetic'), [])
                await queue_index(db, await db.get(DBKnowledgeDocument, document.id))
                await db.commit()
                embed.reset_mock()
                await index_next_document()
                embed.assert_awaited_once_with(['first chunk', 'second chunk'])
            stored = await self.stored(document.id)
            self.assertEqual((stored.embedding_model, stored.index_status), (embedding_signature(), 'ready'))
            async with self.case.factory() as db:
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
            await add_document_text(db, document, 'saved text', {})
            await db.commit()
        with self.embeddings(failing=('saved text',)):
            await index_next_document()
        response = await self.case.client.post(f'/api/knowledge/personal/documents/{document.id}/reindex', headers=self.case.headers)
        self.assertEqual(response.json()['index_status'], 'pending')
        with self.embeddings():
            await index_next_document()
        async with self.case.factory() as db:
            self.assertEqual((await db.get(DBPersonalLibraryDocument, document.id)).index_status, 'ready')

    async def test_invalid_embedding_dimension_and_values_are_rejected(self):
        invalid = [[1.0], [float('nan')] * settings.EMBEDDING_DIMENSIONS, [0.0] * settings.EMBEDDING_DIMENSIONS]
        for vector in invalid:
            with patch.object(llm_service, 'get_embeddings', AsyncMock(return_value=[vector])):
                with self.assertRaises(ValueError):
                    await rag_service.embed_query('synthetic')
                self.assertEqual(await rag_service.embed_texts(['synthetic']), [None])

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
