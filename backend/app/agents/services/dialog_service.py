"""对话管理服务 - 多轮对话与教学意图提取（PostgreSQL 持久化版）"""
import logging
import uuid as _uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.entity import (
    ChatSession, ChatMessage, MessageRole,
    TeachingIntent, ChatRequest, ChatResponse
)
from app.entity.db import DBChatSession, DBChatMessage,DBUploadedFile
from app.agents.services.llm_service import llm_service
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.services.memory_service import destroy_session_memory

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


async def process_chat(db: AsyncSession, request: ChatRequest, user_id: Optional[_uuid.UUID] = None) -> ChatResponse:
    """处理对话请求"""
    # 获取或创建会话
    session = await get_or_create_session(db, request.session_id, user_id=user_id)
    # 只接受当前用户自己上传的附件
    from app.services.upload_utils import filter_owned_file_ids
    request.file_ids = await filter_owned_file_ids(db, user_id, request.file_ids)

    # 添加用户消息到数据库
    user_msg = DBChatMessage(
        session_id=session.id,
        role=MessageRole.USER.value,
        content=request.message,
        attachments=request.file_ids or [],
    )
    db.add(user_msg)
    await db.flush()

    # 更新会话更新时间（子表插入不会自动触发 onupdate）
    await db.execute(
        update(DBChatSession)
        .where(DBChatSession.id == session.id)
        .values(updated_at=_utcnow())
    )

    # 构建LLM消息列表（从数据库加载历史消息）
    result = await db.execute(
        select(DBChatMessage)
        .where(DBChatMessage.session_id == session.id)
        .order_by(DBChatMessage.created_at)
    )
    db_messages = result.scalars().all()

    llm_messages = [{"role": "system", "content": load_prompt_section("dialog.system")}]
    for msg in db_messages:
        llm_messages.append({
            "role": msg.role,
            "content": msg.content,
        })

    # 调用LLM获取回复
    response_text = await llm_service.chat(llm_messages)

    # 添加助手消息到数据库
    assistant_msg = DBChatMessage(
        session_id=session.id,
        role=MessageRole.ASSISTANT.value,
        content=response_text,
    )
    db.add(assistant_msg)

    # 提取教学意图
    intent = await extract_teaching_intent(db, session)

    # 更新会话的教学意图
    await db.execute(
        update(DBChatSession)
        .where(DBChatSession.id == session.id)
        .values(teaching_intent=intent.model_dump() if intent else None)
    )

    # 判断是否可以生成
    suggested_actions = []
    if intent and intent.is_complete:
        suggested_actions = ["generate_ppt", "generate_word", "generate_game"]

    return ChatResponse(
        session_id=str(session.id),
        message=response_text,
        teaching_intent=intent,
        is_intent_complete=intent.is_complete if intent else False,
        suggested_actions=suggested_actions,
    )


async def extract_teaching_intent(
    db: AsyncSession, session: DBChatSession
) -> TeachingIntent:
    """从对话历史中提取教学意图"""
    # 加载消息
    result = await db.execute(
        select(DBChatMessage)
        .where(DBChatMessage.session_id == session.id)
        .order_by(DBChatMessage.created_at)
    )
    db_messages = result.scalars().all()

    if len(db_messages) < 2:
        return TeachingIntent()

    # 构建对话历史字符串
    history = ""
    for msg in db_messages:
        role_name = "教师" if msg.role == MessageRole.USER.value else "助手"
        history += f"{role_name}: {msg.content}\n\n"

    messages = [
        {"role": "system", "content": "你是一个信息提取专家，只返回JSON格式数据。"},
        {"role": "user", "content": load_prompt_section("dialog.intent_extraction") + history},
    ]

    try:
        result_json = await llm_service.extract_json(messages)
        return TeachingIntent(**result_json)
    except Exception as e:
        logger.warning(f"意图提取失败: {e}")
        # 尝试从已有的意图恢复
        if session.teaching_intent:
            return TeachingIntent(**session.teaching_intent)
        return TeachingIntent()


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
    """删除会话，同时清理数据库与 Redis 中的会话记忆。"""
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
