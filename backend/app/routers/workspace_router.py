"""文件上传/下载 API（PostgreSQL 持久化版）"""
import os
import uuid
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from fastapi.responses import FileResponse
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.services import dialog_service
from app.models.db import DBUploadedFile, DBUser
from app.services.file_parser_service import file_parser_service
from app.services.auth import get_current_user
from app.config import settings
from app.database import get_db

router = APIRouter(prefix="/api/workspace", tags=["工作台"])


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定会话详情"""
    session = await dialog_service.get_session(db, session_id, user_id=user.id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session

@router.get("/files/{session_id}")
async def get_files(
    session_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定会话下的所有文件"""
    files = await dialog_service.get_files(db, session_id, user_id=user.id)
    if not files:
        raise HTTPException(status_code=404, detail="文件不存在")
    return files