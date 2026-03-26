import logging
import uuid as _uuid
from datetime import datetime, timezone
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import get_graph
from app.entity import ChatResponse, ChatRequest, MessageRole, TeachingIntent
from app.entity.db import DBChatMessage, DBChatSession
from app.agents.services.dialog_service import _derive_session_title, get_or_create_session
from app.agents.services.llm_service import get_active_llm_configs_for_user

logger = logging.getLogger(__name__)


async def process_graph_chat(
    db: AsyncSession, request: ChatRequest, user_id: Optional[_uuid.UUID] = None
) -> ChatResponse:
    from app.agents.services.memory_service import (
        ensure_session_exists,
        add_message_to_memory,
        get_memory_context,
        check_and_summarize,
    )
    
    session = await get_or_create_session(db, request.session_id, user_id=user_id)
    session_id = str(session.id)
    user_id_str = str(user_id) if user_id else "anonymous"
    
    try:
        await ensure_session_exists(
            session_id=session_id,
            user_id=user_id_str,
            metadata={
                "title": session.title,
                "created_at": session.created_at.isoformat() if session.created_at else None,
            },
        )
    except Exception as e:
        logger.warning(f"Redis memory system unavailable: {e}")

    user_msg = DBChatMessage(
        session_id=session.id,
        role=MessageRole.USER.value,
        content=request.message,
        attachments=request.file_ids or [],
    )
    db.add(user_msg)
    await db.flush()
    
    try:
        await add_message_to_memory(
            session_id=session_id,
            role="user",
            content=request.message,
            metadata={"file_ids": request.file_ids},
        )
    except Exception as e:
        logger.warning(f"Failed to add user message to memory: {e}")

    await db.execute(
        update(DBChatSession)
        .where(DBChatSession.id == session.id)
        .values(updated_at=datetime.now(timezone.utc))
    )

    result = await db.execute(
        select(DBChatMessage)
        .where(DBChatMessage.session_id == session.id)
        .order_by(DBChatMessage.created_at)
    )
    db_messages = result.scalars().all()

    langchain_messages = []
    for msg in db_messages:
        if msg.role == MessageRole.USER.value:
            langchain_messages.append(HumanMessage(content=msg.content))
        elif msg.role == MessageRole.ASSISTANT.value:
            langchain_messages.append(AIMessage(content=msg.content))
        else:
            langchain_messages.append(SystemMessage(content=msg.content))
    
    memory_context = None
    try:
        memory_context = await get_memory_context(session_id, include_summary=True)
    except Exception as e:
        logger.warning(f"Failed to get memory context: {e}")

    llm_configs = await get_active_llm_configs_for_user(user_id, db)
    initial_state = {
        # "messages": langchain_messages,
        "messages": [],
        "current_input": request.message,
        "session_id": session_id,
        "teacher_intent": session.teaching_intent or {},
        "rag_context": session.rag_context or "",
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
        "memory_context": memory_context,
    }

    app_graph = get_graph()
    try:
        final_state = await app_graph.ainvoke(initial_state, {"recursion_limit": 10})
    except Exception as e:
        logger.error("LangGraph execution failed: %s", e)
        raise

    new_messages = final_state.get("messages", [])
    latest_reply = ""
    if new_messages:
        last_msg = new_messages[-1]
        if hasattr(last_msg, "content"):
            latest_reply = last_msg.content
        elif isinstance(last_msg, dict):
            latest_reply = last_msg.get("content", "")

    generated_files = final_state.get("generated_files", {})
    if not latest_reply and generated_files:
        generated_labels = []
        if "ppt" in generated_files:
            generated_labels.append("PPT")
        if "doc" in generated_files:
            generated_labels.append("教案")
        latest_reply = f"我已经完成{'和'.join(generated_labels)}生成，您可以继续下载或提出修改意见。"

    if latest_reply:
        assistant_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.ASSISTANT.value,
            content=latest_reply,
        )
        db.add(assistant_msg)
        
        try:
            await add_message_to_memory(
                session_id=session_id,
                role="assistant",
                content=latest_reply,
            )
        except Exception as e:
            logger.warning(f"Failed to add assistant message to memory: {e}")
        
        try:
            await check_and_summarize(session_id)
        except Exception as e:
            logger.warning(f"Failed to check and summarize: {e}")

    new_intent_dict = final_state.get("teacher_intent", {})
    new_rag_context = final_state.get("rag_context", "")
    new_blueprint = final_state.get("blueprint", {})
    update_values = {}
    if new_intent_dict:
        update_values["teaching_intent"] = new_intent_dict
    if new_rag_context:
        update_values["rag_context"] = new_rag_context
    if new_blueprint:
        update_values["blueprint"] = new_blueprint
    if new_intent_dict:
        session.teaching_intent = new_intent_dict
        derived_title = _derive_session_title(session)
        if derived_title and derived_title != session.title:
            update_values["title"] = derived_title
    if update_values:
        await db.execute(
            update(DBChatSession)
            .where(DBChatSession.id == session.id)
            .values(**update_values)
        )

    intent_model = TeachingIntent(**new_intent_dict) if new_intent_dict else None
    suggested_actions = []
    current_stage = final_state.get("current_stage", "")
    next_best_action = final_state.get("next_best_action", "")
    plan_steps = final_state.get("plan_steps", [])
    missing_fields = final_state.get("missing_fields", [])
    user_confirmation_required = bool(final_state.get("user_confirmation_required", False))
    tool_summary = final_state.get("tool_summary", "")
    tool_sources = final_state.get("tool_sources", [])

    if final_state.get("blueprint") and not generated_files:
        suggested_actions.append("confirm_blueprint")
    elif intent_model and intent_model.is_complete:
        suggested_actions.append("generate_courseware")
    if "ppt" in generated_files:
        suggested_actions.append("download_ppt")
    if "doc" in generated_files:
        suggested_actions.append("download_doc")

    return ChatResponse(
        session_id=str(session.id),
        message=latest_reply or "（系统处理中没有返回新的文本消息）",
        teaching_intent=intent_model,
        is_intent_complete=intent_model.is_complete if intent_model else False,
        suggested_actions=suggested_actions,
        current_stage=current_stage,
        next_best_action=next_best_action,
        plan_steps=plan_steps,
        missing_fields=missing_fields,
        user_confirmation_required=user_confirmation_required,
        generated_files=generated_files,
        tool_summary=tool_summary,
        tool_sources=tool_sources,
    )
