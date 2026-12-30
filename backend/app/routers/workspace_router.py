"""工作台 API（会话列表/文件浏览/统计聚合）"""
import asyncio
import os
import io
import uuid
import zipfile
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Depends, Query, Body
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, case, union_all, literal, or_, text

from app.routers.path_ids import reject_malformed_ids
from app.agents.services import dialog_service
from app.entity.db import (
    DBChatSession,
    DBChatMessage,
    DBCoursewareResult,
    DBUploadedFile,
    DBUser,
    DBOutputedFile,
)
from app.services.auth_service import get_current_user
from app.database import get_db

router = APIRouter(prefix="/api/workspace", tags=["工作台"], dependencies=[Depends(reject_malformed_ids)])


# ─── 全局统计 ───────────────────────────────────────────────

@router.get("/stats")
async def get_workspace_stats(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回当前用户的全局统计数据（含文件类型分布）"""
    session_count = await db.scalar(
        select(func.count()).select_from(DBChatSession)
        .where(DBChatSession.user_id == user.id)
    )
    uploaded_count = await db.scalar(
        select(func.count()).select_from(DBUploadedFile)
        .where(DBUploadedFile.user_id == user.id)
    )
    produced_count = await db.scalar(
        select(func.count()).select_from(DBOutputedFile)
        .where(DBOutputedFile.user_id == user.id)
    )
    primary_output_count = await db.scalar(
        select(func.count()).select_from(DBOutputedFile)
        .where(
            DBOutputedFile.user_id == user.id,
            DBOutputedFile.primary_file_id.is_(None),
        )
    )
    courseware_count = await db.scalar(
        select(func.count()).select_from(DBCoursewareResult)
        .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
        .where(DBChatSession.user_id == user.id)
    )
    message_count = await db.scalar(
        select(func.count()).select_from(DBChatMessage)
        .join(DBChatSession, DBChatMessage.session_id == DBChatSession.id)
        .where(
            DBChatSession.user_id == user.id,
            DBChatMessage.role == "user",
        )
    )

    # 文件类型分布（产出文件按 kind 分组）
    type_result = await db.execute(
        select(DBOutputedFile.kind, func.count().label("count"))
        .where(
            DBOutputedFile.user_id == user.id,
            DBOutputedFile.primary_file_id.is_(None),
        )
        .group_by(DBOutputedFile.kind)
        .order_by(desc("count"))
    )
    type_distribution = [
        {"type": row.kind or "未知", "count": row.count}
        for row in type_result.all()
    ]

    status_result = await db.execute(
        select(DBCoursewareResult.status, func.count().label("count"))
        .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
        .where(DBChatSession.user_id == user.id)
        .group_by(DBCoursewareResult.status)
        .order_by(desc("count"))
    )
    courseware_status = [
        {"status": row.status or "unknown", "count": row.count}
        for row in status_result.all()
    ]

    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    activity_by_day = {
        day.isoformat(): {
            "date": day.isoformat(),
            "label": f"{day.month}/{day.day}",
            "messages": 0,
            "coursewares": 0,
            "uploads": 0,
            "outputs": 0,
        }
        for day in days
    }
    start_at = datetime.combine(days[0], time.min, tzinfo=timezone.utc)

    def add_to_day(created_at, key: str):
        if not created_at:
            return
        if created_at.tzinfo:
            day_key = created_at.astimezone(timezone.utc).date().isoformat()
        else:
            day_key = created_at.date().isoformat()
        if day_key in activity_by_day:
            activity_by_day[day_key][key] += 1

    recent_messages = await db.execute(
        select(DBChatMessage.created_at)
        .join(DBChatSession, DBChatMessage.session_id == DBChatSession.id)
        .where(
            DBChatSession.user_id == user.id,
            DBChatMessage.role == "user",
            DBChatMessage.created_at >= start_at,
        )
    )
    for created_at in recent_messages.scalars():
        add_to_day(created_at, "messages")

    recent_coursewares = await db.execute(
        select(DBCoursewareResult.created_at)
        .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
        .where(
            DBChatSession.user_id == user.id,
            DBCoursewareResult.created_at >= start_at,
        )
    )
    for created_at in recent_coursewares.scalars():
        add_to_day(created_at, "coursewares")

    recent_uploads = await db.execute(
        select(DBUploadedFile.created_at).where(
            DBUploadedFile.user_id == user.id,
            DBUploadedFile.created_at >= start_at,
        )
    )
    for created_at in recent_uploads.scalars():
        add_to_day(created_at, "uploads")

    recent_outputs = await db.execute(
        select(DBOutputedFile.created_at).where(
            DBOutputedFile.user_id == user.id,
            DBOutputedFile.primary_file_id.is_(None),
            DBOutputedFile.created_at >= start_at,
        )
    )
    for created_at in recent_outputs.scalars():
        add_to_day(created_at, "outputs")

    return {
        "total_sessions": session_count or 0,
        "total_messages": message_count or 0,
        "total_uploaded": uploaded_count or 0,
        "total_produced": produced_count or 0,
        "total_primary_outputs": primary_output_count or 0,
        "total_coursewares": courseware_count or 0,
        "type_distribution": type_distribution,
        "courseware_status": courseware_status,
        "activity_7d": list(activity_by_day.values()),
    }


# ─── 全局文件搜索 ─────────────────────────────────────

@router.get("/files/search")
async def search_files(
    q: str = Query("", description="文件名关键词"),
    file_type: Optional[str] = Query(None, description="文件类型筛选"),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """跨会话搜索所有文件（上传+产出）"""
    results = []

    # 搜索上传文件
    uploaded_q = (
        select(DBUploadedFile, DBChatSession.title.label("session_title"))
        .outerjoin(DBChatSession, DBUploadedFile.session_id == DBChatSession.id)
        .where(DBUploadedFile.user_id == user.id)
    )
    if q:
        uploaded_q = uploaded_q.where(DBUploadedFile.filename.ilike(f"%{q}%"))
    if file_type:
        uploaded_q = uploaded_q.where(DBUploadedFile.file_type == file_type)
    uploaded_q = uploaded_q.order_by(desc(DBUploadedFile.created_at)).limit(50)
    uploaded_result = await db.execute(uploaded_q)
    for row in uploaded_result.all():
        f = row[0]
        results.append({
            "id": str(f.id),
            "filename": f.filename,
            "file_type": f.file_type,
            "file_size": f.file_size,
            "created_at": f.created_at.isoformat(),
            "category": "uploaded",
            "session_id": str(f.session_id),
            "session_title": row.session_title or "未命名卷宗",
        })

    # 搜索产出文件
    produced_q = (
        select(DBOutputedFile, DBChatSession.title.label("session_title"))
        .outerjoin(DBChatSession, DBOutputedFile.session_id == DBChatSession.id)
        .where(DBOutputedFile.user_id == user.id)
    )
    if q:
        produced_q = produced_q.where(
            or_(
                DBOutputedFile.filename.ilike(f"%{q}%"),
                DBOutputedFile.kind.ilike(f"%{q}%"),
            )
        )
    if file_type:
        produced_q = produced_q.where(DBOutputedFile.kind == file_type)
    produced_q = produced_q.order_by(desc(DBOutputedFile.created_at)).limit(50)
    produced_result = await db.execute(produced_q)
    for row in produced_result.all():
        p = row[0]
        results.append({
            "id": str(p.id),
            "filename": p.filename or os.path.basename(p.file_path),
            "kind": p.kind,
            "file_size": p.file_size,
            "download_url": f"/api/workspace/outputed-files/{p.id}/download",
            "created_at": p.created_at.isoformat(),
            "category": "produced",
            "session_id": str(p.session_id),
            "session_title": row.session_title or "未命名卷宗",
        })

    # 按时间排序
    results.sort(key=lambda x: x["created_at"], reverse=True)
    return results[:50]


# ─── 活动时间线 ─────────────────────────────────────

@router.get("/activity")
async def get_recent_activity(
    limit: int = Query(10, ge=1, le=50),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回近期活动时间线（会话创建/上传/产出事件）"""
    events = []

    # 最近创建的会话
    session_result = await db.execute(
        select(DBChatSession)
        .where(DBChatSession.user_id == user.id)
        .order_by(desc(DBChatSession.created_at))
        .limit(limit)
    )
    for s in session_result.scalars().all():
        events.append({
            "type": "session",
            "title": s.title or "未命名卷宗",
            "session_id": str(s.id),
            "session_title": s.title or "未命名卷宗",
            "created_at": s.created_at.isoformat(),
        })

    # 最近上传的文件
    uploaded_result = await db.execute(
        select(DBUploadedFile, DBChatSession.title.label("session_title"))
        .outerjoin(DBChatSession, DBUploadedFile.session_id == DBChatSession.id)
        .where(DBUploadedFile.user_id == user.id)
        .order_by(desc(DBUploadedFile.created_at))
        .limit(limit)
    )
    for row in uploaded_result.all():
        f = row[0]
        events.append({
            "type": "uploaded",
            "title": f.filename,
            "session_id": str(f.session_id),
            "session_title": row.session_title or "未命名卷宗",
            "created_at": f.created_at.isoformat(),
        })

    # 最近产出的文件
    produced_result = await db.execute(
        select(DBOutputedFile, DBChatSession.title.label("session_title"))
        .outerjoin(DBChatSession, DBOutputedFile.session_id == DBChatSession.id)
        .where(DBOutputedFile.user_id == user.id)
        .order_by(desc(DBOutputedFile.created_at))
        .limit(limit)
    )
    for row in produced_result.all():
        p = row[0]
        events.append({
            "type": "produced",
            "title": p.filename or os.path.basename(p.file_path),
            "session_id": str(p.session_id),
            "session_title": row.session_title or "未命名卷宗",
            "created_at": p.created_at.isoformat(),
        })

    # 按时间排序，取 top N
    events.sort(key=lambda x: x["created_at"], reverse=True)
    return events[:limit]


# ─── 批量下载 ZIP ───────────────────────────────────

@router.post("/files/batch-download")
async def batch_download_files(
    payload: dict = Body(...),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """批量下载多个文件，打包为 ZIP"""
    from app.services.minio_service import minio_service

    file_items = payload.get("files", [])
    if not file_items:
        raise HTTPException(status_code=400, detail="未选择任何文件")
    if len(file_items) > 100:
        raise HTTPException(status_code=400, detail="最多支持 100 个文件")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in file_items:
            fid = item.get("id")
            category = item.get("category")
            if not fid or not category:
                continue
            try:
                parsed_id = uuid.UUID(fid)
            except Exception:
                continue

            if category == "uploaded":
                result = await db.execute(
                    select(DBUploadedFile).where(
                        DBUploadedFile.id == parsed_id,
                        DBUploadedFile.user_id == user.id,
                    )
                )
                f = result.scalar_one_or_none()
                if not f:
                    continue
                try:
                    data = await asyncio.to_thread(minio_service.download_file, minio_service.files_bucket, f.file_path)
                    zf.writestr(f.filename, data)
                except Exception:
                    continue

            elif category == "produced":
                result = await db.execute(
                    select(DBOutputedFile).where(
                        DBOutputedFile.id == parsed_id,
                        DBOutputedFile.user_id == user.id,
                    )
                )
                p = result.scalar_one_or_none()
                if not p:
                    continue
                try:
                    name = p.filename or os.path.basename(p.file_path)
                    with open(p.file_path, "rb") as fp:
                        zf.writestr(name, fp.read())
                except Exception:
                    continue

    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=batch_download.zip"},
    )


# ─── 会话列表（含文件统计） ─────────────────────────────────

@router.get("/sessions")
async def list_workspace_sessions(
    search: Optional[str] = Query(None, description="按标题模糊搜索"),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回所有会话列表，每项含上传/产出文件数量统计"""
    # 子查询：每个 session 的上传文件数
    uploaded_sub = (
        select(
            DBUploadedFile.session_id,
            func.count().label("uploaded_count"),
        )
        .where(DBUploadedFile.user_id == user.id)
        .group_by(DBUploadedFile.session_id)
        .subquery()
    )
    # 子查询：每个 session 的产出文件数
    produced_sub = (
        select(
            DBOutputedFile.session_id,
            func.count().label("produced_count"),
        )
        .where(DBOutputedFile.user_id == user.id)
        .group_by(DBOutputedFile.session_id)
        .subquery()
    )

    query = (
        select(
            DBChatSession,
            func.coalesce(uploaded_sub.c.uploaded_count, 0).label("uploaded_count"),
            func.coalesce(produced_sub.c.produced_count, 0).label("produced_count"),
        )
        .outerjoin(uploaded_sub, DBChatSession.id == uploaded_sub.c.session_id)
        .outerjoin(produced_sub, DBChatSession.id == produced_sub.c.session_id)
        .where(DBChatSession.user_id == user.id)
    )

    if search:
        query = query.where(DBChatSession.title.ilike(f"%{search}%"))

    query = query.order_by(
        desc(DBChatSession.is_pinned),
        desc(DBChatSession.updated_at),
    )

    result = await db.execute(query)
    rows = result.all()

    return [
        {
            "id": str(session.id),
            "title": session.title,
            "is_pinned": session.is_pinned,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "uploaded_count": uploaded_count,
            "produced_count": produced_count,
        }
        for session, uploaded_count, produced_count in rows
    ]


# ─── 单个会话下的所有文件 ──────────────────────────────────

@router.get("/sessions/{session_id}/files")
async def get_session_files(
    session_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回指定会话下的上传文件和产出文件"""
    try:
        sid = uuid.UUID(session_id)
    except Exception:
        raise HTTPException(status_code=400, detail="无效的 session_id")

    # 验证会话归属
    session_result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == sid,
            DBChatSession.user_id == user.id,
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    # 上传文件
    uploaded_result = await db.execute(
        select(DBUploadedFile)
        .where(
            DBUploadedFile.session_id == sid,
            DBUploadedFile.user_id == user.id,
        )
        .order_by(desc(DBUploadedFile.created_at))
    )
    uploaded_files = uploaded_result.scalars().all()

    # 产出文件
    produced_result = await db.execute(
        select(DBOutputedFile)
        .where(
            DBOutputedFile.session_id == sid,
            DBOutputedFile.user_id == user.id,
        )
        .order_by(desc(DBOutputedFile.created_at))
    )
    produced_files = produced_result.scalars().all()

    # 预计算：每种 kind 有多少个主产物，以及每个主产物有多少副产物
    primary_count_by_kind = Counter(
        p.kind for p in produced_files if p.primary_file_id is None
    )
    asset_count_by_primary = Counter(
        str(p.primary_file_id) for p in produced_files if p.primary_file_id is not None
    )

    return {
        "session": {
            "id": str(session.id),
            "title": session.title,
            "is_pinned": session.is_pinned,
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
                "category": "uploaded",
            }
            for f in uploaded_files
        ],
        "produced_files": [
            {
                "id": str(p.id),
                "kind": p.kind,
                "filename": p.filename or os.path.basename(p.file_path),
                "file_size": p.file_size,
                "seq": p.seq,
                "download_url": f"/api/workspace/outputed-files/{p.id}/download",
                "created_at": p.created_at.isoformat(),
                "category": "produced",
                "is_primary": p.primary_file_id is None,
                "has_versions": (
                    primary_count_by_kind[p.kind] > 1
                    or asset_count_by_primary.get(str(p.id), 0) > 0
                ) if p.primary_file_id is None else False,
            }
            for p in produced_files
        ],
    }


# ─── 最近工作台（兼容旧接口） ──────────────────────────────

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
    primary_cnt = Counter(p.kind for p in produced_rows if p.primary_file_id is None)
    asset_cnt = Counter(str(p.primary_file_id) for p in produced_rows if p.primary_file_id is not None)
    produced_files = [
        {
            "id": str(p.id),
            "kind": p.kind,
            "filename": p.filename or os.path.basename(p.file_path),
            "seq": p.seq,
            "download_url": f"/api/workspace/outputed-files/{p.id}/download",
            "created_at": p.created_at.isoformat(),
            "is_primary": p.primary_file_id is None,
            "has_versions": (
                primary_cnt[p.kind] > 1
                or asset_cnt.get(str(p.id), 0) > 0
            ) if p.primary_file_id is None else False,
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
    raw_name = output.filename or os.path.basename(output.file_path)
    safe_name = quote(raw_name, safe='')
    return FileResponse(
        path=output.file_path,
        filename=raw_name,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{safe_name}"},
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
