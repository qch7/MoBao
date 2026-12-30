"""教材导入脚本与关键词检索。视觉向量需要模型权重，这里只验证调用与存储。"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import fitz
import psycopg2
from pgvector.psycopg2 import register_vector
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

import test_generation_tasks
from app.agents.tools import pdf_page_tools
from app.agents.tools.pdf_page_tools import _keyword_terms, pdf_page_toolset
from app.config import settings
from app.entity.db import DBRAGDocument, DBRAGPage, DBRAGPagePatch
from scripts import import_textbooks


class TextbookTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests("test_concurrent_submissions_share_one_active_task")
        await self.case.asyncSetUp()
        self.directory = tempfile.TemporaryDirectory(prefix="mobao-textbook-test-")
        root = Path(self.directory.name)
        self.pdf = root / "数学.pdf"
        with fitz.open() as pdf:
            for text in ("分数的初步认识：把一个蛋糕平均分成两份", "三角形的内角和是 180 度"):
                pdf.new_page().insert_text((72, 72), text, fontname="china-s")
            pdf.save(self.pdf)
        for item in (
            patch.object(settings, "TEXTBOOK_DIR", str(root / "pages")),
            patch.object(import_textbooks, "AsyncSessionLocal", self.case.factory),
            patch.object(pdf_page_tools, "AsyncSessionLocal", self.case.factory),
            patch.object(pdf_page_toolset, "_connect", self.connect),
        ):
            item.start()
            self.addCleanup(item.stop)

    async def asyncTearDown(self):
        await self.case.asyncTearDown()
        self.directory.cleanup()

    def connect(self):
        url = make_url(settings.DATABASE_URL)
        connection = psycopg2.connect(
            host=url.host, port=url.port or 5432, dbname=url.database, user=url.username, password=url.password,
            options=f"-c search_path={self.case.schema},public",
        )
        register_vector(connection)
        return connection

    async def count(self, model):
        async with self.case.factory() as db:
            return await db.scalar(select(func.count()).select_from(model))

    async def test_import_then_search_and_inspect_without_model(self):
        with patch.object(pdf_page_toolset, "vector_search_available", return_value=False):
            result = await import_textbooks.import_pdf(self.pdf, "数学.pdf", grade="初二", subject="数学")
            self.assertIn("2 页有文字", result)
            found = await pdf_page_toolset.search_pdf_pages("分数的认识", subject="数学")
            self.assertIn('"page_num": 1', found)
            self.assertNotIn('"page_num": 2', found)
            self.assertIn('"results": []', await pdf_page_toolset.search_pdf_pages("分数的认识", subject="物理"))
        async with self.case.factory() as db:
            image = await db.scalar(select(DBRAGPage.image_path).where(DBRAGPage.page_num == 1))
        with patch.object(pdf_page_tools.file_parser_service, "parse_file", AsyncMock(return_value="图片内容")):
            self.assertEqual(await pdf_page_toolset.inspect_pdf_page_image(image), "图片内容")

    async def test_reimport_is_skipped_unless_refreshed(self):
        await import_textbooks.import_pdf(self.pdf, "数学.pdf")
        self.assertIn("跳过", await import_textbooks.import_pdf(self.pdf, "数学.pdf"))
        await import_textbooks.import_pdf(self.pdf, "数学.pdf", refresh=True)
        self.assertEqual((await self.count(DBRAGDocument), await self.count(DBRAGPage)), (1, 2))
        self.assertEqual(len(list(Path(settings.TEXTBOOK_DIR).iterdir())), 1)

    async def test_embeddings_are_stored_and_failure_leaves_nothing(self):
        with patch.object(pdf_page_toolset, "encode_page_image", return_value=[[0.1] * 128, [0.2] * 128]):
            await import_textbooks.import_pdf(self.pdf, "数学.pdf", embed=True)
        self.assertEqual(await self.count(DBRAGPagePatch), 4)
        with patch.object(pdf_page_toolset, "encode_page_image", side_effect=RuntimeError("synthetic")):
            with self.assertRaises(RuntimeError):
                await import_textbooks.import_pdf(self.pdf, "other.pdf", embed=True)
        self.assertEqual(await self.count(DBRAGDocument), 1)
        self.assertEqual(len(list(Path(settings.TEXTBOOK_DIR).iterdir())), 1)

    def test_keyword_terms(self):
        self.assertEqual(_keyword_terms("分数 180"), ["分数", "180"])
        self.assertEqual(_keyword_terms("分数的认识"), ["分数", "数的", "的认", "认识"])


if __name__ == "__main__":
    unittest.main()
