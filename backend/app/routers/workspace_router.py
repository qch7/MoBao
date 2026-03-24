"""工作台 API（最近会话/上传文件/产出文件聚合）"""
import os
import uuid
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.agents.services import dialog_service
from app.entity.db import DBChatSession, DBUploadedFile, DBUser, DBOutputedFile
from app.services.auth_service import get_current_user
from app.database import get_db

router = APIRouter(prefix="/api/workspace", tags=["工作台"])

@router.get("/recent")
async def get_recent_workspace(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取最近一次对话的工作台摘要（对话 + 上传文件 + 产出文件）"""
    session_result = await db.execute(
        select(DBChatSession)
        .where(DBChatSession.user_id == user.id)
        .order_by(desc(DBChatSession.updated_at))
        .limit(1)
    )
    session = session_result.scalar_one_or_none()
    if not session:
        return {"session": None, "uploaded_files": [], "produced_files": []}

    files_result = await db.execute(
        select(DBUploadedFile)
        .where(
            DBUploadedFile.user_id == user.id,
            DBUploadedFile.session_id == session.id,
        )
        .order_by(desc(DBUploadedFile.created_at))
        .limit(10)
    )
    uploaded_files = files_result.scalars().all()

    produced_result = await db.execute(
        select(DBOutputedFile)
        .where(
            DBOutputedFile.user_id == user.id,
            DBOutputedFile.session_id == session.id,
        )
        .order_by(desc(DBOutputedFile.created_at))
        .limit(10)
    )
    produced_rows = produced_result.scalars().all()
    produced_files = [
        {
            "id": str(p.id),
            "kind": p.kind,
            "filename": p.filename or os.path.basename(p.file_path),
            "download_url": f"/api/workspace/outputed-files/{p.id}/download",
            "created_at": p.created_at.isoformat(),
        }
        for p in produced_rows
    ]

    return {
        "session": {
            "id": str(session.id),
            "title": session.title,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
        },
        "uploaded_files": [
            {
                "id": str(f.id),
                "filename": f.filename,
                "file_type": f.file_type,
                "file_size": f.file_size,
                "created_at": f.created_at.isoformat(),
            }
            for f in uploaded_files
        ],
        "produced_files": produced_files,
    }
    
    
@router.get("/outputed-files/{output_id}/download")
async def download_outputed_file(
    output_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """下载产出文件（从 outputed_files 表读取）"""
    try:
        parsed_id = uuid.UUID(output_id)
    except Exception:
        raise HTTPException(status_code=400, detail="无效的 output_id")
    result = await db.execute(
        select(DBOutputedFile).where(
            DBOutputedFile.id == parsed_id,
            DBOutputedFile.user_id == user.id,
        )
    )
    output = result.scalar_one_or_none()
    if not output:
        raise HTTPException(status_code=404, detail="产出文件不存在")
    return FileResponse(
        path=output.file_path,
        filename=output.filename or os.path.basename(output.file_path),
        media_type="application/octet-stream",
    )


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
    return files or []
