"""生成任务的提交、恢复查询与失败项重试。"""
import uuid

from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.path_ids import reject_malformed_ids
from app.database import get_db
from app.entity import EditRequest, GenerateRequest
from app.entity.db import DBGenerationTask, DBUser
from app.services.auth_service import get_current_user
from app.services.generation_tasks import get_owned_task, retry_task, serialize_task, submit_edit, submit_task

router = APIRouter(prefix="/api/courseware/tasks", tags=["生成任务"], dependencies=[Depends(reject_malformed_ids)])


@router.post("", status_code=202)
async def create_generation_task(
    request: GenerateRequest,
    idempotency_key: uuid.UUID | None = Header(default=None),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = await submit_task(db, request, user.id, task_id=idempotency_key)
    return serialize_task(task)


@router.post("/edit", status_code=202)
async def create_edit_task(
    request: EditRequest,
    idempotency_key: uuid.UUID | None = Header(default=None),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return serialize_task(await submit_edit(db, request, user.id, task_id=idempotency_key))


@router.get("/latest")
async def latest_generation_task(
    session_id: uuid.UUID,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = await db.scalar(
        select(DBGenerationTask).where(
            DBGenerationTask.session_id == session_id, DBGenerationTask.user_id == user.id,
        ).order_by(DBGenerationTask.created_at.desc()).limit(1)
    )
    return serialize_task(task) if task else None


@router.get("/{task_id}")
async def generation_task_detail(
    task_id: uuid.UUID,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return serialize_task(await get_owned_task(db, task_id, user.id))


@router.post("/{task_id}/retry", status_code=202)
async def retry_generation_task(
    task_id: uuid.UUID,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return serialize_task(await retry_task(db, task_id, user.id))
