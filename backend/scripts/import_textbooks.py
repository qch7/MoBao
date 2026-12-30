"""把教材 PDF 导入页面库，供对话中的教材检索使用。在 backend 目录执行：

    python scripts/import_textbooks.py 教材目录 --grade 初二 --subject 数学
    python scripts/import_textbooks.py 教材目录 --embed      # 同时生成视觉向量（需模型与 requirements-textbook.txt）

每页保存截图和文字层；扫描版 PDF 没有文字层，只能靠 --embed 的视觉向量检索。
已导入的文件（按相对路径判断）会跳过，--refresh 重新导入这些文件。
"""
import argparse
import asyncio
import shutil
import sys
from pathlib import Path

import fitz
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.tools.pdf_page_tools import pdf_page_toolset  # noqa: E402
from app.config import BASE_DIR, settings  # noqa: E402
from app.database import AsyncSessionLocal  # noqa: E402
from app.entity.db import DBRAGDocument, DBRAGPage, DBRAGPagePatch  # noqa: E402

RENDER_DPI = 150


def render_pages(pdf_path: Path, folder: Path) -> list[tuple[int, str, str]]:
    """渲染每页截图并取出文字，返回 (页码, 截图文件名, 文字)。"""
    folder.mkdir(parents=True, exist_ok=True)
    pages = []
    with fitz.open(pdf_path) as pdf:
        for number, page in enumerate(pdf, 1):
            name = f"page_{number}.png"
            page.get_pixmap(dpi=RENDER_DPI).save(folder / name)
            pages.append((number, name, page.get_text().replace("\x00", "").strip()))
    return pages


async def import_pdf(pdf_path: Path, relative: str, *, grade=None, subject=None, embed=False, refresh=False) -> str:
    """导入一个 PDF。整个文件在一个事务中提交，中断时不会留下只有一半页面的教材。"""
    root = (BASE_DIR / settings.TEXTBOOK_DIR).resolve()
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(DBRAGDocument).where(DBRAGDocument.file_path == relative))
        if existing is not None:
            if not refresh:
                return "已存在，跳过"
            await db.delete(existing)
            await db.flush()
        document = DBRAGDocument(file_name=pdf_path.name, file_path=relative, grade=grade, subject=subject)
        db.add(document)
        await db.flush()
        folder = root / str(document.id)
        try:
            pages = await asyncio.to_thread(render_pages, pdf_path, folder)
            document.total_pages = len(pages)
            for number, name, text in pages:
                page = DBRAGPage(doc_id=document.id, page_num=number, image_path=f"{document.id}/{name}", ocr_text=text)
                db.add(page)
                if embed:
                    await db.flush()
                    vectors = await asyncio.to_thread(pdf_page_toolset.encode_page_image, str(folder / name))
                    db.add_all([
                        DBRAGPagePatch(page_id=page.id, patch_idx=index, embedding=vector)
                        for index, vector in enumerate(vectors)
                    ])
            await db.commit()
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        if existing is not None:
            shutil.rmtree(root / str(existing.id), ignore_errors=True)
    with_text = sum(bool(text) for _, _, text in pages)
    note = "" if with_text else "；没有文字层，关键词检索不到，可用 --embed"
    return f"导入 {len(pages)} 页，其中 {with_text} 页有文字{note}"


async def main() -> int:
    parser = argparse.ArgumentParser(description="导入教材 PDF 到页面库")
    parser.add_argument("source", type=Path, help="PDF 文件或目录（递归查找）")
    parser.add_argument("--grade", help="年级，例如 初二")
    parser.add_argument("--subject", help="学科，例如 数学")
    parser.add_argument("--embed", action="store_true", help="用 ColQwen2 生成视觉向量")
    parser.add_argument("--refresh", action="store_true", help="重新导入已存在的文件")
    args = parser.parse_args()

    source = args.source.resolve()
    if args.embed and not pdf_page_toolset.vector_search_available():
        parser.error("--embed 需要先安装 requirements-textbook.txt，并把模型权重放到 PDF_SEARCH_MODEL_PATH")
    files = [source] if source.is_file() else sorted(source.rglob("*.pdf"))
    if not files:
        parser.error(f"没有找到 PDF：{source}")
    failures = 0
    for index, pdf_path in enumerate(files, 1):
        relative = pdf_path.name if source.is_file() else pdf_path.relative_to(source).as_posix()
        try:
            result = await import_pdf(
                pdf_path, relative, grade=args.grade, subject=args.subject, embed=args.embed, refresh=args.refresh,
            )
        except Exception as exc:
            failures += 1
            result = f"失败：{exc}"
        print(f"[{index}/{len(files)}] {relative}：{result}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
