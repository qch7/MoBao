"""共享对象引用保护及可重试清理，兼容历史导入文档复用同一对象的情况。"""
import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.database import AsyncSessionLocal
from app.entity.db import DBKnowledgeDocument, DBPersonalLibraryDocument, DBStorageCleanup
from app.services.minio_service import minio_service, StorageUnavailableError

logger = logging.getLogger(__name__)


async def lock_storage_object(db, bucket, object_name):
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": f"{bucket}/{object_name}"})


async def schedule_cleanup(db, bucket, object_name):
    if object_name:
        await db.execute(insert(DBStorageCleanup).values(
            id=uuid.uuid4(), bucket=bucket, object_name=object_name,
            attempts=0, next_attempt_at=datetime.now(timezone.utc),
        ).on_conflict_do_nothing(index_elements=["bucket", "object_name"]))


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
            referenced = await db.scalar(select(DBPersonalLibraryDocument.id).where(
                DBPersonalLibraryDocument.file_path == job.object_name,
            ).limit(1))
            system_reference = await db.scalar(select(DBKnowledgeDocument.id).where(
                DBKnowledgeDocument.file_path == job.object_name,
            ).limit(1))
            if referenced or system_reference:
                await db.delete(job)
                continue
            try:
                if not await asyncio.to_thread(lambda: minio_service.available):
                    raise StorageUnavailableError("对象存储暂不可用")
                await asyncio.to_thread(minio_service.delete_file, job.bucket, job.object_name)
                await db.delete(job)
            except Exception as exc:
                job.attempts += 1
                job.error_message = str(exc)[:500]
                job.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=min(3600, 10 * 2 ** min(job.attempts, 8)))
                logger.warning("对象清理稍后重试 | object=%s | attempt=%s", job.object_name, job.attempts)
        await db.commit()
