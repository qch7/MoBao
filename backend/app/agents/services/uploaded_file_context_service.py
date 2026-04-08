import logging
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.entity.db import DBUploadedFile

logger = logging.getLogger(__name__)

# 超过此字符数的文件内容将自动走摘要，而非全文注入
_SUMMARIZE_THRESHOLD = 8000

# file_type -> skill name
_SUMMARIZER_MAP = {
    "pdf": "pdf_summarizer",
    "word": "word_summarizer",
}


async def _summarize_content(text: str, file_type: str) -> str:
    """调用对应的摘要 skill 压缩文件内容。"""
    from app.agents.skills.registry import skill_registry

    skill_name = _SUMMARIZER_MAP.get(file_type, "text_summarizer")
    skill = skill_registry.get(skill_name)
    result = await skill.execute({}, text=text)
    return result.get("summary", text)


async def load_uploaded_file_context(
    db: AsyncSession,
    file_ids: Iterable[str] | None,
) -> list[str]:
    """Load extracted content for the given uploaded files.

    When extracted_content exceeds *_SUMMARIZE_THRESHOLD* characters the
    corresponding summarizer skill is invoked so that only a concise summary
    is injected into the conversation prompt, preventing context-window overflow.
    """
    ids = [file_id for file_id in (file_ids or []) if file_id]
    if not ids:
        return []

    result = await db.execute(
        select(DBUploadedFile).where(DBUploadedFile.id.in_(ids))
    )
    files = result.scalars().all()

    context_parts: list[str] = []
    for file in files:
        if not file.extracted_content:
            continue

        content = file.extracted_content
        if len(content) > _SUMMARIZE_THRESHOLD:
            logger.info(
                "File content too large, summarizing | file=%s | chars=%s | threshold=%s",
                file.filename, len(content), _SUMMARIZE_THRESHOLD,
            )
            try:
                content = await _summarize_content(content, file.file_type)
                content = f"[以下为自动摘要]\n{content}"
            except Exception as exc:
                logger.error("Summarization failed for %s: %s", file.filename, exc)
                content = content[:_SUMMARIZE_THRESHOLD] + "\n...[内容过长，已截断]"

        context_parts.append(f"[附件: {file.filename}]\n{content}")
    return context_parts
