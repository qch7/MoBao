"""可重试的文件清理：MinIO 对象和会话的本地生成目录。

清理任务与数据库删除一同提交，由 Worker 执行；仍被其他记录引用的对象不会删除（分享导入的文档复用同一对象）。
"""
import asyncio
import logging
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.config import BASE_DIR, settings
from app.database import AsyncSessionLocal
from app.entity.db import DBKnowledgeDocument, DBPersonalLibraryDocument, DBStorageCleanup, DBUploadedFile
from app.services.minio_service import minio_service, StorageUnavailableError

logger = logging.getLogger(__name__)

# 特殊的“桶”：object_name 是会话 ID，表示删除该会话在本机的生成目录
LOCAL_OUTPUTS = "local:session-outputs"
# 会话删除后，正在执行的生成任务要到下一次心跳才会停止，留出时间避免删完又被写入
LOCAL_OUTPUTS_DELAY_SECONDS = 60


async def lock_storage_object(db, bucket, object_name):
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": f"{bucket}/{object_name}"})


async def schedule_cleanup(db, bucket, object_name, delay_seconds=0):
    if object_name:
        await db.execute(insert(DBStorageCleanup).values(
            id=uuid.uuid4(), bucket=bucket, object_name=object_name,
            attempts=0,
            next_attempt_at=datetime.now(timezone.utc) + timedelta(seconds=delay_seconds),
        ).on_conflict_do_nothing(index_elements=["bucket", "object_name"]))


async def schedule_session_cleanup(db, session_id: uuid.UUID):
    """删除会话前调用：登记它的上传文件和生成目录。"""
    paths = (await db.scalars(select(DBUploadedFile.file_path).where(DBUploadedFile.session_id == session_id))).all()
    for path in paths:
        await schedule_cleanup(db, settings.MINIO_BUCKET_FILES, path)
    await schedule_cleanup(db, LOCAL_OUTPUTS, str(session_id), delay_seconds=LOCAL_OUTPUTS_DELAY_SECONDS)


def _remove_session_outputs(session_id: str) -> None:
    session_id = str(uuid.UUID(session_id))  # 只接受 UUID，路径不会越出下面两个根目录
    engine_root = (BASE_DIR / settings.PPT_RUNTIME_DIR / "output").resolve()
    folders = [(BASE_DIR / settings.OUTPUT_DIR).resolve() / session_id, engine_root / session_id]
    if engine_root.is_dir():
        folders.extend(engine_root.glob(f"{session_id}_*"))
    for folder in folders:
        if Path(folder).is_dir():
            shutil.rmtree(folder)


async def _is_referenced(db, object_name) -> bool:
    for model in (DBPersonalLibraryDocument, DBKnowledgeDocument, DBUploadedFile):
        if await db.scalar(select(model.id).where(model.file_path == object_name).limit(1)):
            return True
    return False


async def _remove(job) -> None:
    if job.bucket == LOCAL_OUTPUTS:
        await asyncio.to_thread(_remove_session_outputs, job.object_name)
        return
    if not await asyncio.to_thread(lambda: minio_service.available):
        raise StorageUnavailableError("对象存储暂不可用")
    await asyncio.to_thread(minio_service.delete_file, job.bucket, job.object_name)


async def process_storage_cleanup(limit=5):
    async with AsyncSessionLocal() as db:
        jobs = list((await db.scalars(select(DBStorageCleanup).where(
            DBStorageCleanup.next_attempt_at <= datetime.now(timezone.utc),
        ).order_by(DBStorageCleanup.next_attempt_at).limit(limit).with_for_update(skip_locked=True))).all())
        for job in jobs:
            locked = await db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtextextended(:key, 0))"), {
                "key": f"{job.bucket}/{job.object_name}",
            })
            if not locked:
                continue
            if job.bucket != LOCAL_OUTPUTS and await _is_referenced(db, job.object_name):
                await db.delete(job)
                continue
            try:
                await _remove(job)
                await db.delete(job)
            except Exception as exc:
                job.attempts += 1
                job.error_message = str(exc)[:500]
                job.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=min(3600, 10 * 2 ** min(job.attempts, 8)))
                logger.warning("对象清理稍后重试 | object=%s | attempt=%s", job.object_name, job.attempts)
        await db.commit()
