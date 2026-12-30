"""会话的查询、更新与删除（对话流程见 graph_dialog_service）"""
import logging
import uuid as _uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.entity import ChatMessage, ChatSession, MessageRole, TeachingIntent
from app.entity.db import DBChatSession, DBChatMessage,DBUploadedFile
from app.agents.services.memory_service import destroy_session_memory
from app.services.storage_cleanup import schedule_session_cleanup

logger = logging.getLogger(__name__)

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


_DEFAULT_TITLES = {"新建对话", "新课件对话", "新对话"}


def _title_from_intent(intent: Optional[dict]) -> str:
    intent = intent or {}
    subject = intent.get("subject") or ""
    topic = intent.get("topic") or ""
    grade_level = intent.get("grade_level") or ""

    parts = [part for part in [grade_level, subject, topic] if part]
    return " - ".join(parts)[:255]


def _derive_session_title(session: DBChatSession) -> str:
    """教师手动改过的标题优先，系统默认标题才按教学意图推导。"""
    if session.title and session.title not in _DEFAULT_TITLES:
        return session.title
    return _title_from_intent(session.teaching_intent) or session.title or "新建对话"


def refreshed_session_title(session: DBChatSession, new_intent: dict) -> Optional[str]:
    """意图更新后需要写回的标题；手动改过的标题返回 None，自动生成的标题继续跟随意图。"""
    generated = not session.title or session.title in _DEFAULT_TITLES \
        or session.title == _title_from_intent(session.teaching_intent)
    title = _title_from_intent(new_intent)
    return title if generated and title and title != session.title else None

async def get_or_create_session(
    db: AsyncSession, session_id: Optional[str] = None, user_id: Optional[_uuid.UUID] = None
) -> DBChatSession:
    """获取或创建对话会话"""
    if session_id:
        stmt = select(DBChatSession).options(selectinload(DBChatSession.messages)).where(DBChatSession.id == session_id)
        if user_id:
            stmt = stmt.where(DBChatSession.user_id == user_id)
        result = await db.execute(stmt)
        session = result.scalar_one_or_none()
        if session:
            return session

    # 创建新会话
    session = DBChatSession(user_id=user_id)
    db.add(session)
    await db.flush()  # 获取 ID
    return session


async def get_session(db: AsyncSession, session_id: str, user_id: Optional[_uuid.UUID] = None) -> Optional[ChatSession]:
    """获取会话（转换为 Pydantic 模型）"""
    from app.agents.services.memory_service import get_bound_profile, list_active_memories

    try:
        _uuid.UUID(str(session_id))
    except ValueError:
        return None

    stmt = (
        select(DBChatSession)
        .options(selectinload(DBChatSession.messages))
        .where(DBChatSession.id == session_id)
    )
    if user_id:
        stmt = stmt.where(DBChatSession.user_id == user_id)
    result = await db.execute(stmt)
    db_session = result.scalar_one_or_none()
    if not db_session:
        return None

    # 转换为 Pydantic 模型
    messages = [
        ChatMessage(
            id=str(msg.id),
            role=MessageRole(msg.role),
            content=msg.content,
            reasoning=msg.reasoning or None,
            status=msg.status,
            timestamp=msg.created_at,
            attachments=msg.attachments or [],
        )
        for msg in db_session.messages
    ]

    intent = None
    if db_session.teaching_intent:
        intent = TeachingIntent(**db_session.teaching_intent)

    active_memories = []
    bound_profile = None
    try:
        active_memories = await list_active_memories(str(db_session.id))
        bound_profile = await get_bound_profile(str(db_session.id))
    except Exception as exc:
        logger.warning("Failed to load Redis session extras | session_id=%s | error=%s", db_session.id, exc)

    return ChatSession(
        id=str(db_session.id),
        title=_derive_session_title(db_session),
        messages=messages,
        teaching_intent=intent,
        knowledge_source=db_session.knowledge_source,
        library_id=str(db_session.library_id) if db_session.library_id else None,
        active_memories=active_memories,
        bound_profile=bound_profile,
        created_at=db_session.created_at,
        updated_at=db_session.updated_at,
    )


async def list_sessions(db: AsyncSession, user_id: Optional[_uuid.UUID] = None) -> list:
    """列出用户的会话"""
    from app.agents.services.memory_service import get_bound_profile

    stmt = select(DBChatSession).order_by(
        DBChatSession.is_pinned.desc(),
        DBChatSession.pinned_at.desc().nulls_last(),
        DBChatSession.updated_at.desc(),
    )
    if user_id:
        stmt = stmt.where(DBChatSession.user_id == user_id)
    result = await db.execute(stmt)
    sessions = result.scalars().all()
    rows = []
    for s in sessions:
        bound_profile = None
        try:
            bound_profile = await get_bound_profile(str(s.id))
        except Exception as exc:
            logger.warning("Failed to load bound profile for session list | session_id=%s | error=%s", s.id, exc)

        rows.append(
            {
                "id": str(s.id),
                "title": _derive_session_title(s),
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
                "is_pinned": bool(getattr(s, "is_pinned", False)),
                "stage": (
                    "designing"
                    if s.blueprint
                    else "clarifying"
                ),
                "bound_profile": bound_profile,
            }
        )
    return rows


async def update_session(
    db: AsyncSession,
    session_id: str,
    *,
    user_id: _uuid.UUID,
    title: Optional[str] = None,
    is_pinned: Optional[bool] = None,
) -> dict:
    """更新会话（置顶/重命名）"""
    try:
        parsed_id = _uuid.UUID(session_id)
    except Exception:
        raise ValueError("invalid_session_id")

    result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == parsed_id,
            DBChatSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise LookupError("session_not_found")

    values = {}
    if title is not None:
        values["title"] = title.strip()
    if is_pinned is not None:
        values["is_pinned"] = bool(is_pinned)
        values["pinned_at"] = _utcnow() if is_pinned else None
    if values:
        values["updated_at"] = _utcnow()
        await db.execute(
            update(DBChatSession)
            .where(DBChatSession.id == parsed_id)
            .values(**values)
        )
        await db.flush()

    return {
        "id": str(session.id),
        "title": values.get("title", session.title),
        "is_pinned": values.get("is_pinned", getattr(session, "is_pinned", False)),
    }


async def delete_session(
    db: AsyncSession,
    session_id: str,
    *,
    user_id: _uuid.UUID,
) -> None:
    """删除会话，同时清理会话记忆，并登记上传文件与生成目录的后台清理。"""
    try:
        parsed_id = _uuid.UUID(session_id)
    except Exception:
        raise ValueError("invalid_session_id")

    result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == parsed_id,
            DBChatSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise LookupError("session_not_found")

    await schedule_session_cleanup(db, session.id)
    await db.delete(session)
    await db.flush()

    redis_deleted = await destroy_session_memory(str(session.id))
    logger.info(
        "Session deleted from DB and Redis | session_id=%s | redis_deleted=%s",
        session.id,
        redis_deleted,
    )

async def get_files(db: AsyncSession, session_id: str, user_id: Optional[_uuid.UUID] = None) -> list:
    """获取会话相关的文件列表"""
    stmt = select(DBUploadedFile).where(DBUploadedFile.session_id == session_id)
    if user_id:
        stmt = stmt.where(DBUploadedFile.user_id == user_id)
    result = await db.execute(stmt)
    files = result.scalars().all()
    return [
        {
            "id": str(f.id),
            "filename": f.filename,
            "file_type": f.file_type,
            "uploaded_at": f.created_at.isoformat(),
        }
        for f in files
    ]
