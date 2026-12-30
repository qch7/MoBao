"""PostgreSQL 生成队列。进度和产物提交后立即可见，Worker 使用独立数据库会话。"""
import asyncio
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func, select, update
import anyio
from app.services.knowledge_selection import selection_snapshot

from app.config import settings
from app.database import AsyncSessionLocal
from app.entity import EditRequest, GenerateRequest, TeachingIntent
from app.entity.db import DBChatSession, DBCoursewareResult, DBGenerationTask, DBOutputedFile
from app.services.artifacts import ARTIFACTS, EditSourceMissing
from app.services.courseware_service import (
    _collect_context, _register_generation_outputs, _serialize_output_file,
)

logger = logging.getLogger(__name__)
ACTIVE_STATUSES = ("queued", "running")
OUTPUT_LABELS = {kind: artifact.label for kind, artifact in ARTIFACTS.items()}
HEARTBEAT_SECONDS = 5
LEASE_SECONDS = 90


def utcnow():
    return datetime.now(timezone.utc)


class TaskOwnershipLost(RuntimeError):
    """任务已被回收或删除，旧 Worker 必须停止提交。"""


class TaskLeaseExpired(RuntimeError):
    """心跳持续失败，执行者主动放弃租约并等待恢复。"""


class ProgressPersistenceLost(BaseException):
    """进度无法持久化时中止生成。

    继承 BaseException：PPT 引擎的 ``except Exception`` 回退逻辑不会吞掉它而继续消费模型请求；
    也不是 CancelledError，不会被误当成 Worker 关闭信号导致整个进程退出。
    """


def serialize_task(task: DBGenerationTask) -> dict:
    steps = {kind: task.steps[kind] for kind in ("context", *OUTPUT_LABELS) if kind in task.steps}
    failed = {
        kind: step.get("error", "生成失败")
        for kind, step in task.steps.items()
        if kind in OUTPUT_LABELS and step["status"] == "failed"
    }
    return {
        "id": str(task.id),
        "session_id": str(task.session_id),
        "courseware_id": str(task.courseware_id),
        "is_edit": bool(task.request_json.get("edit")),
        "status": task.status,
        "stage": task.stage,
        "steps": steps,
        "failed": failed,
        "error_message": task.error_message,
        "retryable": task.status not in ACTIVE_STATUSES and bool(failed),
        "recovery_count": task.recovery_count,
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
        "finished_at": task.finished_at.isoformat() if task.finished_at else None,
    }


def _request_payload(request: GenerateRequest, edit: dict | None) -> dict:
    """任务的请求部分，也用来判断两次提交是否相同。"""
    payload = request.model_dump(mode="json")
    if edit:
        payload["edit"] = edit
    return payload


def _payload_of(task: DBGenerationTask) -> dict:
    return _request_payload(GenerateRequest(**task.request_json), task.request_json.get("edit"))


async def submit_edit(db, request: EditRequest, user_id, task_id=None):
    """把“按意见修改某一版产物”提交到生成队列，结果登记为该版本的子版本。"""
    artifact = ARTIFACTS.get(request.target_kind)
    if artifact is None or artifact.edit is None:
        raise HTTPException(status_code=400, detail="不支持修改这种产物")
    query = select(DBOutputedFile).where(
        DBOutputedFile.session_id == request.session_id, DBOutputedFile.user_id == user_id,
        DBOutputedFile.kind == request.target_kind, DBOutputedFile.primary_file_id.is_(None),
    )
    if request.target_file_id:
        query = query.where(DBOutputedFile.id == request.target_file_id)
    target = await db.scalar(query.order_by(DBOutputedFile.seq.desc()).limit(1))
    if target is None:
        raise HTTPException(status_code=404, detail="没有找到要修改的文件，请先生成")
    try:
        await artifact.load_edit_source(db, target)
    except EditSourceMissing as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    generate = GenerateRequest(
        session_id=request.session_id, **{f"generate_{kind}": kind == request.target_kind for kind in ARTIFACTS},
    )
    edit = {"file_id": str(target.id), "instruction": request.modification}
    return await submit_task(db, generate, user_id, task_id=task_id, edit=edit)


async def submit_task(db, request: GenerateRequest, user_id, task_id=None, retry_of=None, edit=None):
    if not any(getattr(request, f"generate_{kind}") for kind in ARTIFACTS):
        raise HTTPException(status_code=422, detail="请至少选择一种生成内容")

    # 锁定所属会话，序列化重复提交和课件记录的创建。
    session = await db.scalar(
        select(DBChatSession).where(
            DBChatSession.id == request.session_id, DBChatSession.user_id == user_id,
        ).with_for_update()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if not session.teaching_intent:
        raise HTTPException(status_code=400, detail="教学意图未确定，请先完成对话")
    TeachingIntent(**session.teaching_intent)

    if retry_of:
        edit = retry_of.request_json.get("edit")
    payload = _request_payload(request, edit)
    if task_id:
        previous = await db.get(DBGenerationTask, task_id)
        if previous:
            if previous.user_id != user_id or _payload_of(previous) != payload:
                raise HTTPException(status_code=409, detail="请求标识已被使用，请重新提交")
            await db.commit()
            return previous
    if retry_of:
        previous = await db.scalar(select(DBGenerationTask).where(DBGenerationTask.retry_of_id == retry_of.id))
        if previous:
            await db.commit()
            return previous

    active = await db.scalar(select(DBGenerationTask).where(
        DBGenerationTask.session_id == session.id, DBGenerationTask.status.in_(ACTIVE_STATUSES),
    ))
    if active:
        # 重复提交返回同一个任务；涉及修改时内容不同就明确拒绝，避免修改意见被悄悄丢掉
        if (edit or active.request_json.get("edit")) and _payload_of(active) != payload:
            await db.rollback()
            raise HTTPException(status_code=409, detail="当前会话有任务正在执行，请等它完成后再提交")
        await db.commit()
        return active

    if not retry_of:
        await _enforce_daily_quota(db, user_id)

    courseware = await db.scalar(
        select(DBCoursewareResult).where(DBCoursewareResult.session_id == session.id)
        .order_by(DBCoursewareResult.created_at.desc()).limit(1)
    )
    if courseware is None:
        courseware = DBCoursewareResult(session_id=session.id)
        db.add(courseware)
        await db.flush()
    if not edit:
        courseware.status = "pending"
        courseware.error_message = None
    payload["intent_snapshot"] = retry_of.request_json["intent_snapshot"] if retry_of else session.teaching_intent
    payload["blueprint_snapshot"] = retry_of.request_json.get("blueprint_snapshot") if retry_of else session.blueprint
    payload["knowledge_snapshot"] = retry_of.request_json.get("knowledge_snapshot", selection_snapshot(session)) if retry_of else selection_snapshot(session)
    steps = {} if edit else {"context": {"label": "资料整理", "status": "pending"}}
    for kind, label in OUTPUT_LABELS.items():
        if getattr(request, f"generate_{kind}"):
            steps[kind] = {"label": f"修改 {label}" if edit else label, "status": "pending"}
    task = DBGenerationTask(
        id=task_id or uuid.uuid4(), user_id=user_id, session_id=session.id,
        courseware_id=courseware.id, request_json=payload, steps=steps,
        retry_of_id=retry_of.id if retry_of else None,
    )
    db.add(task)
    await db.commit()
    return task


async def _set_courseware_status(db, task, status, error=None):
    """修改任务不改课件状态：改失败了，原来的课件依然可用。"""
    if not task.request_json.get("edit"):
        await db.execute(update(DBCoursewareResult).where(
            DBCoursewareResult.id == task.courseware_id,
        ).values(status=status, error_message=error))


async def _enforce_daily_quota(db, user_id):
    """限制每个用户 24 小时内新建的生成和修改任务数（失败项重试不计入），防止开放注册后被刷模型额度。"""
    limit = settings.GENERATION_DAILY_LIMIT_PER_USER
    if limit <= 0:
        return
    used = await db.scalar(select(func.count()).select_from(DBGenerationTask).where(
        DBGenerationTask.user_id == user_id,
        DBGenerationTask.retry_of_id.is_(None),
        DBGenerationTask.created_at >= utcnow() - timedelta(hours=24),
    ))
    if used >= limit:
        await db.rollback()
        raise HTTPException(status_code=429, detail=f"24 小时内最多生成或修改 {limit} 次课件，请稍后再试")


async def get_owned_task(db, task_id, user_id):
    task = await db.scalar(select(DBGenerationTask).where(
        DBGenerationTask.id == task_id, DBGenerationTask.user_id == user_id,
    ))
    if task is None:
        raise HTTPException(status_code=404, detail="生成任务不存在")
    return task


async def retry_task(db, task_id, user_id):
    original = await get_owned_task(db, task_id, user_id)
    if original.status in ACTIVE_STATUSES:
        await db.commit()
        return original
    failed = serialize_task(original)["failed"]
    if not failed:
        raise HTTPException(status_code=409, detail="该任务没有需要重试的产物")
    payload = GenerateRequest(**original.request_json).model_dump()
    for kind in OUTPUT_LABELS:
        payload[f"generate_{kind}"] = kind in failed
    return await submit_task(db, GenerateRequest(**payload), user_id, retry_of=original)


async def claim_task(worker_id):
    async with AsyncSessionLocal() as db:
        task = await db.scalar(
            select(DBGenerationTask).where(DBGenerationTask.status == "queued")
            .order_by(DBGenerationTask.created_at).limit(1).with_for_update(skip_locked=True)
        )
        if task is None:
            return None
        task.status = "running"
        task.stage = "正在准备修改" if task.request_json.get("edit") else "正在整理参考资料"
        task.worker_id = worker_id
        task.heartbeat_at = utcnow()
        task.updated_at = utcnow()
        await _set_courseware_status(db, task, "generating")
        await db.commit()
        return task


async def _locked_task(db, task_id, worker_id):
    task = await db.scalar(select(DBGenerationTask).where(
        DBGenerationTask.id == task_id, DBGenerationTask.worker_id == worker_id,
        DBGenerationTask.status == "running",
    ).with_for_update())
    if task is None:
        raise TaskOwnershipLost("生成任务已被回收或删除")
    return task


async def save_progress(task_id, worker_id, steps, stage, status="running", error=None):
    async with AsyncSessionLocal() as db:
        task = await _locked_task(db, task_id, worker_id)
        task.steps = {kind: dict(step) for kind, step in steps.items()}
        task.stage = stage
        task.status = status
        task.error_message = error
        task.updated_at = utcnow()
        if status != "running":
            task.finished_at = utcnow()
            await _set_courseware_status(db, task, status, error)
        await db.commit()


async def fail_task(task_id, worker_id, message):
    async with AsyncSessionLocal() as db:
        task = await _locked_task(db, task_id, worker_id)
        steps = {kind: dict(step) for kind, step in task.steps.items()}
    for step in steps.values():
        if step["status"] in ("pending", "running"):
            step.update(status="failed", error=message)
            step.pop("detail", None)
    status = _result_status(steps)
    await save_progress(task_id, worker_id, steps, "生成中断，可重试失败项", status, message)


async def recover_tasks(worker_id=None, task_id=None):
    """回收已退出 Worker 的任务，从未完成产物继续执行，最多自动恢复三次。"""
    async with AsyncSessionLocal() as db:
        query = select(DBGenerationTask).where(DBGenerationTask.status == "running")
        if task_id:
            query = query.where(DBGenerationTask.id == task_id)
        if worker_id:
            query = query.where(DBGenerationTask.worker_id == worker_id)
        else:
            query = query.where(DBGenerationTask.heartbeat_at < utcnow() - timedelta(seconds=LEASE_SECONDS))
        tasks = list((await db.scalars(query.with_for_update(skip_locked=True))).all())
        for task in tasks:
            steps = {kind: dict(step) for kind, step in task.steps.items()}
            interrupted = task.recovery_count >= 3
            message = "生成进程多次中断，请检查服务后重试失败项"
            for step in steps.values():
                if step["status"] in ("pending", "running"):
                    step["status"] = "failed" if interrupted else "pending"
                    step.pop("detail", None)
                    if interrupted:
                        step["error"] = message
            task.steps = steps
            task.status = _result_status(steps) if interrupted else "queued"
            task.stage = "自动恢复次数已用完" if interrupted else "执行进程已中断，等待继续生成"
            task.error_message = message if interrupted else None
            task.recovery_count += 1
            task.worker_id = None
            task.heartbeat_at = None
            task.updated_at = utcnow()
            task.finished_at = utcnow() if interrupted else None
            await _set_courseware_status(db, task, task.status if interrupted else "pending", task.error_message)
        await db.commit()


def _result_status(steps):
    outputs = [step for kind, step in steps.items() if kind in OUTPUT_LABELS]
    successes = sum(step["status"] == "completed" for step in outputs)
    if successes == len(outputs):
        return "completed"
    return "partial_success" if successes else "failed"


async def _renew_lease(task_id, worker_id):
    async with AsyncSessionLocal() as db:
        result = await db.execute(update(DBGenerationTask).where(
            DBGenerationTask.id == task_id, DBGenerationTask.worker_id == worker_id,
            DBGenerationTask.status == "running",
        ).values(heartbeat_at=utcnow()))
        await db.commit()
        if result.rowcount == 0:
            raise TaskOwnershipLost("任务已被回收")


async def _heartbeat(task_id, worker_id):
    last_success = time.monotonic()
    while True:
        await asyncio.sleep(HEARTBEAT_SECONDS)
        remaining = LEASE_SECONDS - (time.monotonic() - last_success)
        if remaining <= 0:
            raise TaskLeaseExpired("无法续约，等待任务恢复")
        try:
            # 用 wait_for 而不是 asyncio.timeout（3.11+），避免在旧版本上 AttributeError 被下面的
            # except Exception 吞掉、导致每个任务都在租约到期后被回收。
            await asyncio.wait_for(_renew_lease(task_id, worker_id), timeout=remaining)
            last_success = time.monotonic()
        except TaskOwnershipLost:
            raise
        except Exception:
            logger.warning("生成任务心跳暂时失败，租约内重试", exc_info=True)


async def _generate_output(kind, request, intent, context):
    return await ARTIFACTS[kind].generate(request, intent, context)


async def _edit_output(kind, edit, task):
    from app.agents.services.llm_service import get_active_llm_configs_for_user

    artifact = ARTIFACTS[kind]
    async with AsyncSessionLocal() as db:
        target = await db.get(DBOutputedFile, uuid.UUID(edit["file_id"]))
        if target is None:
            raise EditSourceMissing("要修改的文件已被删除")
        source = await artifact.load_edit_source(db, target)
        llm_configs = await get_active_llm_configs_for_user(task.user_id, db)
    return await artifact.edit(task.session_id, source, edit["instruction"], llm_configs)


async def _prepare_context(task, intent):
    from app.agents.services.llm_service import get_active_llm_configs_for_user
    from app.agents.services.ppt_engines import get_user_ppt_engine, resolve_engine

    async with AsyncSessionLocal() as db:
        session = await db.get(DBChatSession, task.session_id)
        if session is None:
            raise TaskOwnershipLost("会话已删除")
        reference_summary, rag_context = await _collect_context(
            db, session, intent, knowledge_selection=task.request_json.get("knowledge_snapshot"),
        )
        llm_configs = await get_active_llm_configs_for_user(task.user_id, db)
        engine = resolve_engine(await get_user_ppt_engine(db, task.user_id))
    return {
        "reference_summary": reference_summary, "rag_context": rag_context,
        "llm_configs": llm_configs, "engine": engine,
        "blueprint": task.request_json.get("blueprint_snapshot"),
    }


async def _execute_task(task):
    request = GenerateRequest(**task.request_json)
    intent = TeachingIntent(**task.request_json["intent_snapshot"])
    steps = {kind: dict(step) for kind, step in task.steps.items()}
    edit = task.request_json.get("edit")
    context = {}
    if not edit and any(step["status"] == "pending" for kind, step in steps.items() if kind in OUTPUT_LABELS):
        steps["context"]["status"] = "running"
        await save_progress(task.id, task.worker_id, steps, "正在整理参考资料")
        context = await _prepare_context(task, intent)
        steps["context"]["status"] = "completed"

    async def ppt_progress(message):
        steps["ppt"]["detail"] = message
        try:
            await save_progress(task.id, task.worker_id, steps, message)
        except Exception as exc:
            # 进度失去持久化能力时停止生成，避免引擎回退后继续消费模型请求。
            raise ProgressPersistenceLost("无法保存任务进度") from exc

    context["progress_callback"] = ppt_progress
    for kind in OUTPUT_LABELS:
        if kind not in steps or steps[kind]["status"] in ("completed", "failed"):
            continue
        label = OUTPUT_LABELS[kind]
        steps[kind]["status"] = "running"
        await save_progress(task.id, task.worker_id, steps, f"正在{'修改' if edit else '生成'}{label}")
        try:
            if edit:
                manifest = await _edit_output(kind, edit, task)
            else:
                manifest = await _generate_output(kind, request, intent, context)
            async with AsyncSessionLocal() as db:
                current = await _locked_task(db, task.id, task.worker_id)
                records = await _register_generation_outputs(
                    db, manifest, user_id=task.user_id, session_id=task.session_id,
                    courseware_id=task.courseware_id,
                    parent_file_id=uuid.UUID(edit["file_id"]) if edit else None,
                    user_prompt=edit["instruction"] if edit else "失败项重试" if task.retry_of_id else "原始生成",
                )
                steps[kind].update(status="completed", file_ids=[str(f.id) for f in records.values()])
                steps[kind].pop("detail", None)
                current.steps = {key: dict(step) for key, step in steps.items()}
                current.stage = f"{label}已保存"
                current.updated_at = utcnow()
                await db.commit()
        except TaskOwnershipLost:
            raise
        except Exception as exc:
            logger.exception("生成任务 %s 的 %s 失败", task.id, kind)
            steps[kind].update(status="failed", error=str(exc)[:500] or f"{label}{'修改' if edit else '生成'}失败")
            steps[kind].pop("detail", None)
            await save_progress(task.id, task.worker_id, steps, f"{label}{'修改' if edit else '生成'}失败")
    status = _result_status(steps)
    stages = {"completed": "修改完成", "failed": "修改失败，原版本不受影响"} if edit else {
        "completed": "课件生成完成", "partial_success": "部分产物失败，可单独重试", "failed": "课件生成失败",
    }
    errors = "；".join(step["error"] for step in steps.values() if step.get("error")) or None
    await save_progress(task.id, task.worker_id, steps, stages[status], status, errors)


async def run_task(task):
    execution = asyncio.create_task(_execute_task(task))
    heartbeat = asyncio.create_task(_heartbeat(task.id, task.worker_id))
    failure = None
    try:
        done, _ = await asyncio.wait(
            (execution, heartbeat), timeout=settings.GENERATION_TASK_TIMEOUT,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not done:
            raise asyncio.TimeoutError()
        if execution.done():
            execution.result()
        else:
            heartbeat.result()
    except (Exception, asyncio.CancelledError, ProgressPersistenceLost) as exc:
        failure = exc
    finally:
        heartbeat.cancel()
        execution.cancel()
        with anyio.CancelScope(shield=True):
            await asyncio.gather(execution, heartbeat, return_exceptions=True)
    if isinstance(failure, ProgressPersistenceLost):
        # 任务被删除/回收时只需停止；否则（数据库暂时不可用）交给恢复逻辑重新排队。
        failure = failure.__cause__ if isinstance(failure.__cause__, TaskOwnershipLost) else TaskLeaseExpired(str(failure))
    with anyio.CancelScope(shield=True):
        if isinstance(failure, TaskOwnershipLost):
            logger.info("生成任务 %s 已回收，停止执行", task.id)
        elif isinstance(failure, (TaskLeaseExpired, asyncio.CancelledError)):
            await recover_tasks(worker_id=task.worker_id, task_id=task.id)
        elif failure is not None:
            logger.error("生成任务 %s 执行中断 | %s", task.id, failure)
            message = "生成超时，请重试失败项" if isinstance(failure, asyncio.TimeoutError) else str(failure)[:500]
            try:
                await fail_task(task.id, task.worker_id, message or "生成执行被中断，请重试失败项")
            except TaskOwnershipLost:
                pass
    if isinstance(failure, asyncio.CancelledError):
        raise failure


async def wait_for_result(task_id, user_id):
    """保留原 /generate 的同步响应格式，执行过程同样进入持久化队列。"""
    # 排队 + 执行 + 一次自动恢复的余量；Worker 未运行时不再无限挂起请求
    deadline = time.monotonic() + settings.GENERATION_TASK_TIMEOUT * 2
    while True:
        if time.monotonic() > deadline:
            raise HTTPException(status_code=504, detail="课件仍在生成或排队中，请到生成任务列表查看进度")
        async with AsyncSessionLocal() as db:
            task = await get_owned_task(db, task_id, user_id)
            if task.status not in ACTIVE_STATUSES:
                if task.status == "failed":
                    raise HTTPException(status_code=500, detail=task.error_message or "课件生成失败")
                file_ids = [
                    uuid.UUID(fid) for kind in OUTPUT_LABELS
                    for fid in task.steps.get(kind, {}).get("file_ids", [])
                ]
                files = list((await db.scalars(select(DBOutputedFile).where(DBOutputedFile.id.in_(file_ids)))).all())
                files_by_id = {file.id: file for file in files}
                return {
                    "id": str(task.courseware_id), "status": "completed",
                    "files": [_serialize_output_file(files_by_id[fid]) for fid in file_ids if fid in files_by_id],
                    "failed": serialize_task(task)["failed"], "message": task.stage,
                }
        await asyncio.sleep(2)
