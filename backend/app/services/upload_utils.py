"""上传文件的通用校验：大小上限、安全扩展名、附件归属。"""
import os
import re
import uuid
from typing import Iterable, Optional

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings

_EXT_RE = re.compile(r"^\.[A-Za-z0-9]{1,10}$")


def safe_ext(filename: Optional[str]) -> str:
    """只保留形如 .pdf 的扩展名，防止奇怪的文件名进入临时路径或对象名。"""
    ext = os.path.splitext(filename or "")[1]
    return ext.lower() if _EXT_RE.match(ext) else ""


async def read_upload_limited(file: UploadFile) -> bytes:
    """读取上传文件；超过 MAX_UPLOAD_MB 时返回 413，避免整文件读入内存被滥用。"""
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status_code=413, detail=f"文件过大，单个文件最大 {settings.MAX_UPLOAD_MB} MB")
    return content


async def filter_owned_file_ids(
    db: AsyncSession,
    user_id: Optional[uuid.UUID],
    file_ids: Optional[Iterable[str]],
) -> list[str]:
    """只保留属于当前用户、且是合法 UUID 的上传文件 id（保持原顺序、去重）。

    防止通过伪造 file_ids 把别人的上传文件内容带进自己的对话或课件，
    也避免非 UUID 字符串写入 attachments 后让后续生成接口报错。
    """
    from app.entity.db import DBUploadedFile

    parsed: list[uuid.UUID] = []
    for raw in file_ids or []:
        try:
            value = uuid.UUID(str(raw))
        except (ValueError, TypeError):
            continue
        if value not in parsed:
            parsed.append(value)
    if not parsed or user_id is None:
        return []

    result = await db.execute(
        select(DBUploadedFile.id).where(
            DBUploadedFile.id.in_(parsed),
            DBUploadedFile.user_id == user_id,
        )
    )
    owned = set(result.scalars().all())
    return [str(v) for v in parsed if v in owned]
