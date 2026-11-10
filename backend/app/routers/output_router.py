"""生成资源按会话归属鉴权，覆盖主文件及未单独登记的预览资源。"""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import BASE_DIR, settings
from app.database import get_db
from app.entity.db import DBChatSession, DBUser
from app.services.auth_service import get_current_user

router = APIRouter()


@router.get("/outputs/{relative_path:path}", include_in_schema=False)
async def output_resource(
    relative_path: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    root = (BASE_DIR / settings.OUTPUT_DIR).resolve()
    try:
        requested = Path(relative_path)
        session_id = uuid.UUID(requested.parts[0])
        candidate = (root / requested).resolve()
        resolved = candidate.relative_to(root)
        if len(resolved.parts) < 2 or uuid.UUID(resolved.parts[0]) != session_id:
            raise ValueError("resource outside session")
    except (ValueError, IndexError):
        raise HTTPException(status_code=404, detail="资源不存在")
    owned = await db.scalar(select(DBChatSession.id).where(
        DBChatSession.id == session_id, DBChatSession.user_id == user.id,
    ))
    if owned is None or not candidate.is_file():
        raise HTTPException(status_code=404, detail="资源不存在")
    return FileResponse(candidate)
