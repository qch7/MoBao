"""文件上传/下载 API（MinIO 持久化版）"""
import asyncio
import os
import uuid
import tempfile
import io
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.routers.path_ids import reject_malformed_ids
from app.entity import UploadedFile
from app.entity.db import DBUploadedFile, DBUser
from app.agents.services.file_parser_service import file_parser_service
from app.services.auth_service import get_current_user
from app.agents.services.llm_service import get_active_llm_configs_for_user
from app.config import settings
from app.services.upload_utils import read_upload_limited, safe_ext
from app.services.minio_service import StorageUnavailableError, storage_unavailable_message
from app.database import get_db
from app.entity import FileType

router = APIRouter(prefix="/api/files", tags=["文件管理"], dependencies=[Depends(reject_malformed_ids)])
logger = logging.getLogger(__name__)


def _resolve_soffice_path() -> str | None:
    configured = os.getenv("SOFFICE_PATH")
    if configured and os.path.exists(configured):
        return configured

    discovered = shutil.which("soffice") or shutil.which("soffice.exe") or shutil.which("soffice.com")
    if discovered:
        return discovered

    common_windows_path = Path(r"C:\Program Files\LibreOffice\program\soffice.com")
    if common_windows_path.exists():
        return str(common_windows_path)

    return None


def _convert_ppt_to_pptx(ppt_path: str) -> str:
    """将.ppt文件转换为.pptx格式，返回转换后的文件路径"""
    soffice_path = _resolve_soffice_path()
    if not soffice_path:
        raise RuntimeError("LibreOffice 未安装或未配置 SOFFICE_PATH，无法转换 PPT")

    source = Path(ppt_path)
    if not source.exists():
        raise FileNotFoundError(f"源文件不存在: {ppt_path}")

    with tempfile.TemporaryDirectory(prefix="ppt-convert-") as temp_dir:
        output_dir = Path(temp_dir)
        command = [
            soffice_path,
            "--headless",
            "--convert-to",
            "pptx",
            "--outdir",
            str(output_dir),
            str(source),
        ]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                "LibreOffice PPT 转 PPTX 失败: "
                f"{completed.stderr.strip() or completed.stdout.strip() or 'unknown error'}"
            )

        generated_pptx = output_dir / f"{source.stem}.pptx"
        if not generated_pptx.exists():
            raise RuntimeError("LibreOffice 转换已执行，但未找到输出的 PPTX 文件")

        output_path = source.with_suffix(".pptx")
        shutil.move(str(generated_pptx), str(output_path))

    return str(output_path)

def _parse_uuid(value: str, *, field_name: str = "id") -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except Exception:
        raise HTTPException(status_code=400, detail=f"无效的 {field_name}")


from typing import Optional
from app.entity.db import DBChatSession

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    description: str = Form(""),
    session_id: Optional[str] = Form(None),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传参考资料文件"""
    temp_paths: list[str] = []
    try:
        from app.services.minio_service import minio_service
        if file_parser_service.detect_file_type(file.filename or "") == FileType.OTHER:
            raise HTTPException(status_code=400, detail="不支持的文件类型")
        # 存储不可用时尽早返回，免得用户等文件解析完才看到错误
        if not await asyncio.to_thread(lambda: minio_service.available):
            raise StorageUnavailableError(storage_unavailable_message())

        # 提供了 session_id 则必须是当前用户自己的会话；未提供时在解析成功后再创建，失败不留空会话
        if session_id:
            owned = await db.execute(
                select(DBChatSession.id).where(
                    DBChatSession.id == _parse_uuid(session_id, field_name="session_id"),
                    DBChatSession.user_id == user.id,
                )
            )
            if owned.scalar_one_or_none() is None:
                raise HTTPException(status_code=404, detail="会话不存在")
        llm_configs = await get_active_llm_configs_for_user(user.id, db)
        # 解析（含视觉/语音模型调用）可能持续数分钟：先结束事务，把连接还给连接池
        await db.commit()

        # 读取文件内容（限制大小）
        content = await read_upload_limited(file)
        if not content:
            raise HTTPException(status_code=400, detail="文件内容为空")
        file_id = str(uuid.uuid4())
        ext = safe_ext(file.filename)

        # 先保存到本地临时文件，供解析器使用
        tmp_path = os.path.join(tempfile.gettempdir(), f"{file_id}{ext}")
        temp_paths.append(tmp_path)
        with open(tmp_path, "wb") as f:
            f.write(content)

        # 如果是 .ppt 文件，先转换为 .pptx
        if ext.lower() == ".ppt":
            try:
                tmp_path = await asyncio.to_thread(_convert_ppt_to_pptx, tmp_path)
                temp_paths.append(tmp_path)
                ext = ".pptx"
                logger.info("PPT 文件已转换为 PPTX: %s -> %s", file.filename, tmp_path)
                with open(tmp_path, "rb") as f:
                    content = f.read()
                use_file_type = FileType.PPT
            except Exception as e:
                logger.error("PPT 转 PPTX 失败: %s", e)
                raise HTTPException(status_code=500, detail=f"PPT 文件转换失败: {str(e)}")
        else:
            use_file_type = None

        # 解析文件内容
        file_type = use_file_type if use_file_type else file_parser_service.detect_file_type(file.filename)
        selected_parser_config = None
        if file_type in (FileType.IMAGE, FileType.VIDEO, FileType.AUDIO):
            selected_parser_config = file_parser_service.choose_parser_llm_config(file_type, llm_configs)
            logger.info(
                "Upload parser config selected | filename=%s | file_type=%s | provider=%s | model=%s | base_url=%s",
                file.filename,
                file_type.value,
                selected_parser_config.get("provider", ""),
                selected_parser_config.get("model", ""),
                selected_parser_config.get("base_url", ""),
            )
        extracted_content = await file_parser_service.parse_file(
            tmp_path,
            file_type,
            llm_config=selected_parser_config if file_type in (FileType.IMAGE, FileType.VIDEO, FileType.AUDIO) else None,
            llm_configs=llm_configs,
        )

        # 上传到 MinIO
        object_name = f"{user.id}/{file_id}{ext}"
        content_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation" if ext == ".pptx" else (file.content_type or "application/octet-stream")
        await asyncio.to_thread(
            minio_service.upload_file,
            bucket=minio_service.files_bucket,
            object_name=object_name,
            content=content,
            content_type=content_type,
        )

        if session_id:
            # 解析期间会话可能已被删除，重新确认归属
            still_owned = await db.scalar(select(DBChatSession.id).where(
                DBChatSession.id == uuid.UUID(session_id), DBChatSession.user_id == user.id,
            ))
            if still_owned is None:
                await asyncio.to_thread(minio_service.delete_file, minio_service.files_bucket, object_name)
                raise HTTPException(status_code=404, detail="会话不存在")
        else:
            new_session = DBChatSession(user_id=user.id, title="新课件对话")
            db.add(new_session)
            await db.flush()
            session_id = str(new_session.id)

        # 创建数据库记录（file_path 存 MinIO object_name）
        db_file = DBUploadedFile(
            id=uuid.UUID(file_id),
            user_id=user.id,
            session_id=uuid.UUID(session_id),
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
            "session_id": session_id,
            "filename": file.filename,
            "file_type": file_type.value,
            "file_size": len(content),
            "extracted_preview": extracted_content[:500] + "..." if len(extracted_content) > 500 else extracted_content,
            "message": "文件上传并解析成功",
        }
    except HTTPException:
        raise
    except StorageUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception("文件上传失败: %s", e)
        raise HTTPException(status_code=500, detail=f"文件上传失败: {str(e)}")
    finally:
        # 解析失败或 .ppt 转换后，原始/转换文件都要删除，避免用户资料残留在系统临时目录
        for path in temp_paths:
            try:
                os.remove(path)
            except OSError:
                pass


@router.get("/batch")
async def get_files_batch(
    ids: str = Query("", description="逗号分隔的文件ID列表"),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """批量获取文件信息（用于对话历史附件渲染）"""
    raw_ids = [s.strip() for s in (ids or "").split(",") if s.strip()]
    if not raw_ids:
        return []

    file_ids: list[uuid.UUID] = []
    for fid in raw_ids:
        try:
            file_ids.append(uuid.UUID(fid))
        except Exception:
            continue

    if not file_ids:
        return []

    result = await db.execute(
        select(DBUploadedFile).where(
            DBUploadedFile.user_id == user.id,
            DBUploadedFile.id.in_(file_ids),
        )
    )
    files = result.scalars().all()
    return [
        {
            "id": str(f.id),
            "session_id": str(f.session_id),
            "filename": f.filename,
            "file_type": f.file_type,
            "file_size": f.file_size,
            "description": f.description,
            "created_at": f.created_at.isoformat(),
        }
        for f in files
    ]


@router.get("/{file_id}")
async def get_file_info(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取文件信息"""
    db_file = await _get_db_file(db, file_id, user_id=user.id)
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
        "session_id": str(db_file.session_id),
    }


@router.get("/{file_id}/content")
async def get_file_content(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取文件解析后的文本内容"""
    db_file = await _get_db_file(db, file_id, user_id=user.id)
    if not db_file:
        raise HTTPException(status_code=404, detail="文件不存在")
    return {"content": db_file.extracted_content}


@router.get("/{file_id}/download")
async def download_file(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载原始文件（从 MinIO 获取）"""
    from app.services.minio_service import minio_service

    db_file = await _get_db_file(db, file_id, user_id=user.id)
    if not db_file:
        raise HTTPException(status_code=404, detail="文件不存在")

    try:
        data = await asyncio.to_thread(minio_service.download_file, minio_service.files_bucket, db_file.file_path)
    except StorageUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="文件下载失败")

    from urllib.parse import quote
    safe_filename = quote(db_file.filename, safe='')
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{safe_filename}"},
    )


async def _get_db_file(
    db: AsyncSession,
    file_id: str,
    *,
    user_id: Optional[uuid.UUID] = None,
) -> Optional[DBUploadedFile]:
    """从数据库获取文件记录"""
    parsed_id = _parse_uuid(file_id, field_name="file_id")
    stmt = select(DBUploadedFile).where(DBUploadedFile.id == parsed_id)
    if user_id:
        stmt = stmt.where(DBUploadedFile.user_id == user_id)
    result = await db.execute(
        stmt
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
