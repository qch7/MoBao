"""对话管理服务 - 多轮对话与教学意图提取（PostgreSQL 持久化版）"""
import logging
import uuid as _uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.models import (
    ChatSession, ChatMessage, MessageRole,
    TeachingIntent, ChatRequest, ChatResponse
)
from app.models.db import DBChatSession, DBChatMessage,DBUploadedFile
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _derive_session_title(session: DBChatSession) -> str:
    """Derive a readable session title from teaching intent when available."""
    intent = session.teaching_intent or {}
    subject = intent.get("subject") or ""
    topic = intent.get("topic") or ""
    grade_level = intent.get("grade_level") or ""

    parts = [part for part in [grade_level, subject, topic] if part]
    if parts:
        return " - ".join(parts)[:255]
    return session.title or "新建对话"

SYSTEM_PROMPT = """你是一位专业的AI教学助手，名叫"教学智能体"。你的核心任务是通过多轮对话深入理解教师的教学思路，并协助生成高质量的课件。

【你的工作流程】
1. 友好地与教师打招呼，询问他们要制作什么课件
2. 通过主动提问，逐步了解以下教学要素：
   - 学科和主题
   - 年级/学段
   - 课时时长
   - 教学目标（知识目标、能力目标、情感目标）
   - 核心知识点清单和逻辑顺序
   - 重点和难点
   - 教学方法（讲授、讨论、实验、演示等）
   - 互动设计（提问、小游戏、分组活动等）
   - 风格偏好（简洁/详细、学术/趣味等）
3. 在需求不明确时主动追问细节
4. 每当收集到足够信息时，进行总结确认
5. 当所有要素收集完毕后，总结所有需求供教师确认

【对话原则】
- 每次只问1-2个问题，避免信息过载
- 使用亲切、专业的语气
- 当教师上传了参考资料时，主动询问如何利用这些资料
- 可以给出建议和示例来启发教师的思路
- 及时总结已收集的信息，让教师确认

【重要】当教师确认需求完整时，在回复中明确告知"需求已确认，可以开始生成课件了"。"""

INTENT_EXTRACTION_PROMPT = """请根据以下对话历史，提取教师的教学意图。以JSON格式返回以下字段：

{
    "subject": "学科名称",
    "topic": "具体主题",
    "grade_level": "年级/学段",
    "duration": "课时时长",
    "teaching_goals": ["教学目标1", "教学目标2"],
    "knowledge_points": ["知识点1", "知识点2"],
    "key_points": ["重点1", "重点2"],
    "difficult_points": ["难点1"],
    "teaching_methods": ["教学方法1"],
    "interaction_design": ["互动设计1"],
    "style_preference": "风格偏好描述",
    "additional_notes": "其他备注",
    "is_complete": false
}

注意：
- 只填写对话中明确提及或可以合理推断的内容
- 未提及的字段保留空字符串或空数组
- is_complete 只在所有关键信息（学科、主题、知识点、教学目标）都已明确时才设为true
- 不要编造信息

对话历史：
"""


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

    llm_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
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
        {"role": "user", "content": INTENT_EXTRACTION_PROMPT + history},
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
            timestamp=msg.created_at,
            attachments=msg.attachments or [],
        )
        for msg in db_session.messages
    ]

    intent = None
    if db_session.teaching_intent:
        intent = TeachingIntent(**db_session.teaching_intent)

    return ChatSession(
        id=str(db_session.id),
        title=_derive_session_title(db_session),
        messages=messages,
        teaching_intent=intent,
        created_at=db_session.created_at,
        updated_at=db_session.updated_at,
    )


async def list_sessions(db: AsyncSession, user_id: Optional[_uuid.UUID] = None) -> list:
    """列出用户的会话"""
    stmt = select(DBChatSession).order_by(
        DBChatSession.is_pinned.desc(),
        DBChatSession.pinned_at.desc().nulls_last(),
        DBChatSession.updated_at.desc(),
    )
    if user_id:
        stmt = stmt.where(DBChatSession.user_id == user_id)
    result = await db.execute(stmt)
    sessions = result.scalars().all()
    return [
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
        }
        for s in sessions
    ]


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
    """删除会话（级联删除消息/附件记录由 DB 约束负责）"""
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
