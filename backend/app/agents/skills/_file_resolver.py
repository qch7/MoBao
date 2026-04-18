"""
文件解析 helper —— summarizer 家族 skill 在工具路径下（未预填 text）时
根据 query + session_id + file_ids 从数据库找到最匹配的文件并取出已提取的文本。
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Optional, Tuple

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.entity.db import DBUploadedFile
from app.entity.schemas import FileType

logger = logging.getLogger(__name__)


_EXT_MAP = {
    ".pdf": FileType.PDF,
    ".doc": FileType.WORD,
    ".docx": FileType.WORD,
    ".txt": FileType.TEXT,
    ".md": FileType.TEXT,
    ".markdown": FileType.TEXT,
    ".html": FileType.TEXT,
    ".htm": FileType.TEXT,
    ".css": FileType.TEXT,
    ".js": FileType.TEXT,
    ".ts": FileType.TEXT,
    ".jsx": FileType.TEXT,
    ".tsx": FileType.TEXT,
    ".csv": FileType.TEXT,
    ".json": FileType.TEXT,
    ".xml": FileType.TEXT,
    ".yaml": FileType.TEXT,
    ".yml": FileType.TEXT,
    ".ini": FileType.TEXT,
    ".conf": FileType.TEXT,
    ".log": FileType.TEXT,
    ".sql": FileType.TEXT,
    ".py": FileType.TEXT,
    ".java": FileType.TEXT,
    ".c": FileType.TEXT,
    ".cpp": FileType.TEXT,
    ".h": FileType.TEXT,
}


def detect_file_type(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    return _EXT_MAP.get(ext, FileType.OTHER)


def score_file_match(file: DBUploadedFile, query: str) -> int:
    if not query:
        return 1
    q = query.lower()
    score = 0
    if q in (file.filename or "").lower():
        score += 5
    if q in (file.description or "").lower():
        score += 3
    if q in (file.extracted_content or "").lower():
        score += 8
    return score


async def resolve_target_file_text(
    query: str,
    session_id: Optional[str],
    file_ids: Optional[list[str]],
    expected_type: Optional[str] = None,
) -> Tuple[str, str]:
    """根据 session + 可选 file_ids 查找最匹配 query 的文件并返回 (text, filename)。

    expected_type 若给出，则优先挑该类型；没有匹配则退回最高分文件。
    未命中返回 ("", "")。
    """
    if not session_id:
        return "", ""
    try:
        parsed_session_id = uuid.UUID(str(session_id))
    except Exception:
        logger.warning("resolve_target_file_text 无效 session_id: %s", session_id)
        return "", ""

    async with AsyncSessionLocal() as db:
        stmt = select(DBUploadedFile).where(
            DBUploadedFile.session_id == parsed_session_id
        )
        if file_ids:
            parsed_ids = []
            for fid in file_ids:
                try:
                    parsed_ids.append(uuid.UUID(str(fid)))
                except Exception:
                    continue
            if parsed_ids:
                stmt = stmt.where(DBUploadedFile.id.in_(parsed_ids))
        result = await db.execute(stmt)
        files = result.scalars().all()

    if not files:
        return "", ""

    if expected_type:
        typed = [
            f for f in files
            if (f.file_type or detect_file_type(f.filename)) == expected_type
        ]
        pool = typed or files
    else:
        pool = files

    if query:
        ranked = sorted(pool, key=lambda f: score_file_match(f, query), reverse=True)
        target = ranked[0]
    else:
        with_content = [f for f in pool if (f.extracted_content or "").strip()]
        target = with_content[0] if with_content else pool[0]

    text = (target.extracted_content or "").strip()
    return text, target.filename or ""
