"""文件上传/下载 API（PostgreSQL 持久化版）"""
import os
import uuid
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from fastapi.responses import FileResponse
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models import UploadedFile
from app.models.db import DBUploadedFile, DBUser
from app.services.file_parser_service import file_parser_service
from app.services.auth import get_current_user
from app.config import settings
from app.database import get_db

router = APIRouter(prefix="/api/files", tags=["文件管理"])


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    description: str = Form(""),
    session_id: str = Form(...),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传参考资料文件"""
    try:
        # 生成唯一ID和保存路径
        file_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1]
        save_filename = f"{file_id}{ext}"
        save_path = os.path.join(settings.UPLOAD_DIR, save_filename)

        # 保存文件
        content = await file.read()
        with open(save_path, "wb") as f:
            f.write(content)

        # 检测文件类型
        file_type = file_parser_service.detect_file_type(file.filename)

        # 解析文件内容
        extracted_content = await file_parser_service.parse_file(save_path, file_type)

        # 创建数据库记录
        db_file = DBUploadedFile(
            id=uuid.UUID(file_id),
            user_id=user.id,
            session_id=uuid.UUID(session_id),
            filename=file.filename,
            file_type=file_type.value,
            file_path=save_path,
            file_size=len(content),
            description=description,
            extracted_content=extracted_content,
        )
        db.add(db_file)
        await db.flush()

        return {
            "id": file_id,
            "session_id": session_id,
            "filename": file.filename,
            "file_type": file_type.value,
            "file_size": len(content),
            "extracted_preview": extracted_content[:500] + "..." if len(extracted_content) > 500 else extracted_content,
            "message": "文件上传并解析成功",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件上传失败: {str(e)}")


@router.get("/{file_id}")
async def get_file_info(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取文件信息"""
    db_file = await _get_db_file(db, file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="文件不存在")
    return {
        "id": str(db_file.id),
        "filename": db_file.filename,
        "file_type": db_file.file_type,
        "file_path": db_file.file_path,
        "file_size": db_file.file_size,
        "description": db_file.description,
        "created_at": db_file.created_at.isoformat(),
    }


@router.get("/{file_id}/content")
async def get_file_content(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取文件解析后的文本内容"""
    db_file = await _get_db_file(db, file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="文件不存在")
    return {"content": db_file.extracted_content}


@router.get("/{file_id}/download")
async def download_file(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载原始文件"""
    db_file = await _get_db_file(db, file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(
        path=db_file.file_path,
        filename=db_file.filename,
        media_type="application/octet-stream",
    )


async def _get_db_file(db: AsyncSession, file_id: str) -> Optional[DBUploadedFile]:
    """从数据库获取文件记录"""
    result = await db.execute(
        select(DBUploadedFile).where(DBUploadedFile.id == file_id)
    )
    return result.scalar_one_or_none()


async def get_uploaded_file(db: AsyncSession, file_id: str) -> Optional[UploadedFile]:
    """获取上传的文件记录（供其他模块调用，返回 Pydantic 模型）"""
    db_file = await _get_db_file(db, file_id)
    if not db_file:
        return None
    return UploadedFile(
        id=str(db_file.id),
        session_id=str(db_file.session_id),
        filename=db_file.filename,
        file_type=db_file.file_type,
        file_path=db_file.file_path,
        file_size=db_file.file_size,
        description=db_file.description,
        extracted_content=db_file.extracted_content,
    )
