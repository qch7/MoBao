"""文件上传/下载 API（MinIO 持久化版）"""
import os
import uuid
import tempfile
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from fastapi.responses import StreamingResponse
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import io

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
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传参考资料文件"""
    try:
        from app.services.minio_service import minio_service

        # 读取文件内容
        content = await file.read()
        file_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1]

        # 先保存到本地临时文件，供解析器使用
        tmp_path = os.path.join(tempfile.gettempdir(), f"{file_id}{ext}")
        with open(tmp_path, "wb") as f:
            f.write(content)

        # 解析文件内容
        file_type = file_parser_service.detect_file_type(file.filename)
        extracted_content = await file_parser_service.parse_file(tmp_path, file_type)

        # 上传到 MinIO
        object_name = f"{user.id}/{file_id}{ext}"
        minio_service.upload_file(
            bucket=minio_service.files_bucket,
            object_name=object_name,
            content=content,
            content_type=file.content_type or "application/octet-stream",
        )

        # 删除本地临时文件
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

        # 创建数据库记录（file_path 存 MinIO object_name）
        db_file = DBUploadedFile(
            id=uuid.UUID(file_id),
            user_id=user.id,
            filename=file.filename,
            file_type=file_type.value,
            file_path=object_name,
            file_size=len(content),
            description=description,
            extracted_content=extracted_content,
        )
        db.add(db_file)
        await db.flush()

        return {
            "id": file_id,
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
    """下载原始文件（从 MinIO 获取）"""
    from app.services.minio_service import minio_service

    db_file = await _get_db_file(db, file_id)
    if not db_file:
        raise HTTPException(status_code=404, detail="文件不存在")

    try:
        data = minio_service.download_file(minio_service.files_bucket, db_file.file_path)
    except Exception:
        raise HTTPException(status_code=500, detail="文件下载失败")

    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{db_file.filename}"'},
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
        filename=db_file.filename,
        file_type=db_file.file_type,
        file_path=db_file.file_path,
        file_size=db_file.file_size,
        description=db_file.description,
        extracted_content=db_file.extracted_content,
    )
