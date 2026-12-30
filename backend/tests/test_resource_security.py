"""资源鉴权、页面图片白名单及共享对象生命周期的集成回归。"""
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, Mock, PropertyMock, patch

from PIL import Image
from sqlalchemy import func, select, update

import test_generation_tasks
from app.config import settings
from app.entity.db import DBPersonalLibrary, DBPersonalLibraryDocument, DBRAGDocument, DBRAGPage, DBStorageCleanup, DBUploadedFile
from app.agents.services import dialog_service
from app.routers import graph_chat_router, knowledge_router, output_router
from app.agents.tools import pdf_page_tools
from app.services import storage_cleanup


class ResourceSecurityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests("test_concurrent_submissions_share_one_active_task")
        await self.case.asyncSetUp()
        self.case.client._transport.app.include_router(output_router.router)
        self.case.client._transport.app.include_router(knowledge_router.router)
        self.patches = [
            patch.object(settings, "OUTPUT_DIR", self.case.temp_dir.name),
            patch.object(pdf_page_tools, "AsyncSessionLocal", self.case.factory),
            patch.object(storage_cleanup, "AsyncSessionLocal", self.case.factory),
        ]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()
        await self.case.asyncTearDown()

    async def test_generated_resource_requires_owner_authentication(self):
        folder = Path(self.case.temp_dir.name) / str(self.case.session.id)
        folder.mkdir()
        (folder / "asset.txt").write_text("synthetic private asset", encoding="utf-8")
        url = f"/outputs/{self.case.session.id}/asset.txt"
        self.assertEqual((await self.case.client.get(url)).status_code, 401)
        self.assertEqual((await self.case.client.get(url, headers=self.case.headers)).status_code, 200)
        from app.services.auth_service import create_access_token
        other = {"Authorization": "Bearer " + create_access_token(str(self.case.other_user.id), self.case.other_user.username)}
        self.assertEqual((await self.case.client.get(url, headers=other)).status_code, 404)
        self.assertEqual((await self.case.client.get("/outputs/not-a-session/asset.txt", headers=self.case.headers)).status_code, 404)

    async def test_pdf_tool_rejects_unregistered_and_non_image_files(self):
        path = Path(self.case.temp_dir.name) / "private.txt"
        path.write_text("synthetic secret", encoding="utf-8")
        parser = AsyncMock()
        with patch.object(pdf_page_tools.file_parser_service, "parse_file", parser):
            response = await pdf_page_tools.pdf_page_toolset.inspect_pdf_page_image(str(path))
            self.assertIn("not registered", response)
            async with self.case.factory() as db:
                document = DBRAGDocument(file_name="synthetic.pdf", file_path="synthetic.pdf")
                db.add(document)
                await db.flush()
                db.add(DBRAGPage(doc_id=document.id, page_num=1, image_path=str(path)))
                await db.commit()
            response = await pdf_page_tools.pdf_page_toolset.inspect_pdf_page_image(str(path))
            self.assertIn("invalid", response)
            parser.assert_not_awaited()

    async def test_registered_image_remains_available(self):
        path = Path(self.case.temp_dir.name) / "page.png"
        Image.new("RGB", (10, 10)).save(path)
        async with self.case.factory() as db:
            document = DBRAGDocument(file_name="synthetic.pdf", file_path="synthetic.pdf")
            db.add(document)
            await db.flush()
            db.add(DBRAGPage(doc_id=document.id, page_num=1, image_path=str(path)))
            await db.commit()
        with patch.object(pdf_page_tools.file_parser_service, "parse_file", AsyncMock(return_value="image content")) as parser:
            result = await pdf_page_tools.pdf_page_toolset.inspect_pdf_page_image(str(path))
        self.assertEqual(result, "image content")
        self.assertEqual(parser.call_args.args[0], str(path))

    async def test_imported_document_deletion_preserves_shared_source_object(self):
        async with self.case.factory() as db:
            library = DBPersonalLibrary(user_id=self.case.user.id, name="source", share_code="audit123")
            db.add(library)
            await db.flush()
            original = DBPersonalLibraryDocument(
                library_id=library.id, user_id=self.case.user.id,
                filename="source.pdf", file_path="synthetic/shared-source.pdf",
            )
            db.add(original)
            await db.commit()
            imported = await knowledge_router.import_shared_library(library.share_code, name=None, user=self.case.other_user, db=db)
            imported_id = imported["library"]["id"]
            imported_doc = await db.scalar(select(DBPersonalLibraryDocument).where(DBPersonalLibraryDocument.library_id == imported_id))
            await knowledge_router.delete_personal_document(str(imported_doc.id), user=self.case.other_user, db=db)
            await db.commit()
        with patch.object(storage_cleanup.minio_service, "delete_file", Mock()) as remove:
            await storage_cleanup.process_storage_cleanup()
            remove.assert_not_called()
            async with self.case.factory() as db:
                await knowledge_router.delete_personal_document(str(original.id), user=self.case.user, db=db)
                await db.commit()
            with patch.object(type(storage_cleanup.minio_service), "available", new_callable=PropertyMock, return_value=True):
                await storage_cleanup.process_storage_cleanup()
            remove.assert_called_once_with(settings.MINIO_BUCKET_KNOWLEDGE, "synthetic/shared-source.pdf")
        async with self.case.factory() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(DBStorageCleanup)), 0)

    async def test_cleanup_survives_unavailable_storage_and_transaction_rollback(self):
        async with self.case.factory() as db:
            await storage_cleanup.schedule_cleanup(db, settings.MINIO_BUCKET_KNOWLEDGE, "synthetic/rollback.pdf")
            await db.rollback()
        async with self.case.factory() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(DBStorageCleanup)), 0)
            await storage_cleanup.schedule_cleanup(db, settings.MINIO_BUCKET_KNOWLEDGE, "synthetic/retry.pdf")
            await db.commit()
        with patch.object(type(storage_cleanup.minio_service), "available", new_callable=PropertyMock, return_value=False):
            await storage_cleanup.process_storage_cleanup()
        async with self.case.factory() as db:
            job = await db.scalar(select(DBStorageCleanup))
            self.assertEqual(job.attempts, 1)
            self.assertIsNotNone(job.error_message)

    async def test_deleting_session_removes_uploads_and_generated_folders(self):
        root = Path(self.case.temp_dir.name)
        session_id, other_id = str(self.case.session.id), str(uuid.uuid4())
        engine_root = root / "runtime" / "output"
        mine = [root / session_id, engine_root / session_id, engine_root / f"{session_id}_run1"]
        others = [root / other_id, engine_root / f"{other_id}_run1"]
        for folder in mine + others:
            folder.mkdir(parents=True)
            (folder / "deck.pptx").write_text("synthetic", encoding="utf-8")
        async with self.case.factory() as db:
            db.add(DBUploadedFile(
                user_id=self.case.user.id, session_id=self.case.session.id,
                filename="a.pdf", file_type="pdf", file_path="synthetic/upload.pdf",
            ))
            await db.commit()
        self.case.client._transport.app.include_router(graph_chat_router.router)
        with patch.object(dialog_service, "destroy_session_memory", AsyncMock(return_value=True)):
            response = await self.case.client.delete(f"/api/agent/chat/sessions/{session_id}", headers=self.case.headers)
        self.assertEqual(response.status_code, 200, response.text)
        with patch.object(settings, "PPT_RUNTIME_DIR", str(root / "runtime")), \
                patch.object(storage_cleanup.minio_service, "delete_file", Mock()) as remove, \
                patch.object(type(storage_cleanup.minio_service), "available", new_callable=PropertyMock, return_value=True):
            await storage_cleanup.process_storage_cleanup()
            remove.assert_called_once_with(settings.MINIO_BUCKET_FILES, "synthetic/upload.pdf")
            self.assertTrue(all(folder.exists() for folder in mine))  # 生成目录延迟清理
            async with self.case.factory() as db:
                await db.execute(update(DBStorageCleanup).values(next_attempt_at=datetime.now(timezone.utc)))
                await db.commit()
            await storage_cleanup.process_storage_cleanup()
        self.assertFalse(any(folder.exists() for folder in mine))
        self.assertTrue(all(folder.exists() for folder in others))
        async with self.case.factory() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(DBStorageCleanup)), 0)
