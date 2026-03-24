from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.entity.db import DBUploadedFile


async def load_uploaded_file_context(
    db: AsyncSession,
    file_ids: Iterable[str] | None,
) -> list[str]:
    """Load extracted content for the given uploaded files."""
    ids = [file_id for file_id in (file_ids or []) if file_id]
    if not ids:
        return []

    result = await db.execute(
        select(DBUploadedFile).where(DBUploadedFile.id.in_(ids))
    )
    files = result.scalars().all()

    context_parts: list[str] = []
    for file in files:
        if file.extracted_content:
            context_parts.append(f"[附件: {file.filename}]\n{file.extracted_content}")
    return context_parts
