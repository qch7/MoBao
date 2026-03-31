import json
import logging
import uuid as _uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional, List, Dict

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import get_graph
from app.entity import ChatResponse, ChatRequest, MessageRole, TeachingIntent
from app.entity.db import DBChatMessage, DBChatSession, DBTeacherProfile
from app.agents.services.rag_service import rag_service
from app.config import settings
from app.agents.services.dialog_service import _derive_session_title, get_or_create_session
from app.agents.services.llm_service import get_active_llm_configs_for_user
from app.agents.services.memory_service import (
    ensure_session_exists,
    add_message_to_memory,
    get_memory_context,
    check_and_summarize,
    remove_active_memory,
    list_active_memories,
    bind_profile_to_session,
    get_bound_profile,
    remember_user_explicit_memory,
    silently_extract_active_memories,
    silently_update_long_term_profile,
    extract_long_term_rag_memory,
)
from collections.abc import Awaitable, Callable

StreamCallback = Callable[[str], Awaitable[None]]
logger = logging.getLogger(__name__)

async def chat_stream(
    db: AsyncSession, request: ChatRequest, user_id: Optional[_uuid.UUID] = None,
    on_chunk: StreamCallback | None = None
) -> ChatResponse:  # ✅ 直接返回 ChatResponse
    """
    异步处理聊天请求，将结果流式返回给客户端
    """
    full_content: List[str] = []  # 收集所有流式输出
    final_messages: List = []

    try:
        session = await get_or_create_session(db, request.session_id, user_id=user_id)
        session_id = str(session.id)
        user_id_str = str(user_id) if user_id else "anonymous"
        is_new_session = request.session_id is None
        
        # 绑定 profile
        try:
            await ensure_session_exists(
                session_id=session_id,
                user_id=user_id_str,
                metadata={
                    "title": session.title,
                    "created_at": session.created_at.isoformat() if session.created_at else None,
                },
            )
            if is_new_session:
                bound_profile = await _resolve_bound_profile_summary(
                    db=db, user_id=user_id, selected_profile_id=request.selected_profile_id,
                )
                if bound_profile:
                    await bind_profile_to_session(session_id, bound_profile)
        except Exception as e:
            logger.warning(f"Redis memory system unavailable: {e}")
        
        # 保存用户消息
        user_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.USER.value,
            content=request.message,
            attachments=request.file_ids or [],
        )
        db.add(user_msg)
        await db.flush()
        
        # 记忆库添加用户消息
        try:
            await add_message_to_memory(
                session_id=session_id, role="user", content=request.message,
                metadata={"file_ids": request.file_ids},
            )
        except Exception as e:
            logger.warning(f"Failed to add user message to memory: {e}")

        # 构建图初始状态
        llm_configs = await get_active_llm_configs_for_user(user_id, db)
        initial_state = {
            "messages": [],
            "current_input": request.message,
            "session_id": session_id,
            "teacher_intent": session.teaching_intent or {},
            "rag_context": [],
            "blueprint": session.blueprint or {},
            "required_outputs": ["ppt", "doc"],
            "generated_files": {},
            "llm_configs": llm_configs,
            "next_route": None,
            "error_occurred": False,
            "file_ids": request.file_ids or [],
            "current_stage": "clarifying",
            "plan_steps": [],
            "missing_fields": [],
            "next_best_action": "",
            "user_confirmation_required": False,
            "route_reason": "",
            "tool_summary": "",
            "tool_sources": [],
            "memory_context": [],
        }

        # 运行图（流式）
        app_graph = get_graph()
        async for event in app_graph.astream_events(
            initial_state,
            {"recursion_limit": 10},
            version="v1"
        ):
            if not on_chunk:
                continue

            # ✅ 输出流式 token
            if event["event"] == "on_chat_model_stream":
                chunk = event["data"].get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    content = chunk.content
                    full_content.append(content)
                    await on_chunk(content)  # 只传纯文本给接口

        # ==============================
        # ✅ 构建 ChatResponse（完全按你的格式）
        # ==============================
        full_text = "".join(full_content)
        bound_profile = await get_bound_profile(session_id)

        return ChatResponse(
            session_id=session_id,
            message=full_text,  # 完整回答
            teaching_intent=initial_state.get("teacher_intent"),
            is_intent_complete=True,
            suggested_actions=[],
            current_stage=initial_state.get("current_stage", ""),
            next_best_action=initial_state.get("next_best_action", ""),
            plan_steps=initial_state.get("plan_steps", []),
            missing_fields=initial_state.get("missing_fields", []),
            user_confirmation_required=initial_state.get("user_confirmation_required", False),
            generated_files=initial_state.get("generated_files", {}),
            tool_summary=initial_state.get("tool_summary", ""),
            tool_sources=initial_state.get("tool_sources", []),
            active_memories=[],
            bound_profile=bound_profile,
        )

    finally:
        try:
            await db.commit()
        except Exception as e:
            logger.warning(f"Failed to commit transaction: {e}")
            try:
                await db.rollback()
            except Exception as rollback_error:
                logger.error(f"Failed to rollback transaction: {rollback_error}")


async def _resolve_bound_profile_summary(
    db: AsyncSession, user_id: Optional[_uuid.UUID], selected_profile_id: Optional[str],
) -> Optional[dict]:
    # 你的代码完全不变
    if not user_id:
        return None

    stmt = select(DBTeacherProfile).where(DBTeacherProfile.user_id == user_id)
    if selected_profile_id:
        stmt = stmt.where(DBTeacherProfile.id == selected_profile_id)
    else:
        stmt = stmt.where(DBTeacherProfile.is_default == True)

    result = await db.execute(stmt)
    profile = result.scalar_one_or_none()
    if profile is None and selected_profile_id:
        fallback = await db.execute(
            select(DBTeacherProfile)
            .where(DBTeacherProfile.user_id == user_id, DBTeacherProfile.is_default == True)
        )
        profile = fallback.scalar_one_or_none()
    if profile is None:
        return None

    return {
        "id": str(profile.id),
        "name": profile.name,
        "grade": profile.grade,
        "subject": profile.subject,
        "region": profile.region,
        "teaching_styles": profile.teaching_styles or [],
    }