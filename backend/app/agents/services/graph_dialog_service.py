import json
import logging
import re
import uuid as _uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional, Callable, Awaitable

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import get_graph
from app.entity import ChatResponse, ChatRequest, MessageRole, TeachingIntent
from app.entity.db import DBChatMessage, DBChatSession, DBTeacherProfile
from app.agents.services.rag_service import rag_service
from app.config import settings
from app.agents.services.dialog_service import _derive_session_title, get_or_create_session
from app.agents.services.llm_service import get_active_llm_configs_for_user

logger = logging.getLogger(__name__)
SESSION_RAG_BLOCK_MARKER = "【会话历史检索】"
CROSS_SESSION_RAG_BLOCK_MARKER = "【跨会话历史检索】"

# 流式回调定义
StreamCallback = Callable[[str], Awaitable[None]]


def _extract_memory_command(message: str) -> tuple[Optional[str], str]:
    text = (message or "").strip()
    if not text:
        return None, ""

    normalized = re.sub(r"\s+", "", text)
    if normalized in {"查看我的记忆", "查看记忆", "我的记忆", "看看我的记忆"}:
        return "list", ""

    remember_match = re.match(r"^(请?你?帮?我?记住)(.+)$", text)
    if remember_match:
        return "remember", remember_match.group(2).strip("：:，, 。")

    forget_match = re.match(r"^(请?你?帮?我?忘记)(.+)$", text)
    if forget_match:
        return "forget", forget_match.group(2).strip("：:，, 。")

    return None, ""


def _strip_transient_session_rag_blocks(rag_context: str) -> str:
    """移除误写入持久层的临时检索块，避免在 prompt 中重复注入。"""
    if not rag_context:
        return ""
    marker_indexes = [
        index
        for index in (
            rag_context.find(SESSION_RAG_BLOCK_MARKER),
            rag_context.find(CROSS_SESSION_RAG_BLOCK_MARKER),
        )
        if index != -1
    ]
    if not marker_indexes:
        return rag_context.strip()
    return rag_context[: min(marker_indexes)].strip()


def _sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _stream_segment(stream: str, phase: str, content: str = "", **extra) -> str:
    return _sse_event(
        "segment",
        {
            "stream": stream,
            "phase": phase,
            "content": content,
            **extra,
        },
    )


def _chunk_text(text: str, chunk_size: int = 28) -> list[str]:
    normalized = text or ""
    return [normalized[i : i + chunk_size] for i in range(0, len(normalized), chunk_size)] or [""]


async def _resolve_bound_profile_summary(
    db: AsyncSession,
    user_id: Optional[_uuid.UUID],
    selected_profile_id: Optional[str],
) -> Optional[dict]:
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


async def _get_user_turn_count(db: AsyncSession, session_id) -> int:
    result = await db.execute(
        select(func.count(DBChatMessage.id)).where(
            DBChatMessage.session_id == session_id,
            DBChatMessage.role == MessageRole.USER.value,
        )
    )
    return int(result.scalar() or 0)


# ========================
# ✨ 核心：改成流式版本
# ========================
async def process_graph_chat_stream(
    db: AsyncSession,
    request: ChatRequest,
    user_id: Optional[_uuid.UUID] = None,
    on_chunk: Optional[StreamCallback] = None
) -> ChatResponse:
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
    
    full_content = []  # 收集流式内容
    session = await get_or_create_session(db, request.session_id, user_id=user_id)
    session_id = str(session.id)
    user_id_str = str(user_id) if user_id else "anonymous"
    is_new_session = request.session_id is None
    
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
                db=db,
                user_id=user_id,
                selected_profile_id=request.selected_profile_id,
            )
            if bound_profile:
                await bind_profile_to_session(session_id, bound_profile)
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

    # 记忆命令处理（非流式，直接返回）
    command, payload = _extract_memory_command(request.message)
    if command:
        reply = ""
        active_memories = []
        bound_profile = None
        try:
            if command == "remember":
                if not payload:
                    reply = "您可以直接告诉我需要记住什么，例如：记住我喜欢喝咖啡。"
                else:
                    remember_result = await remember_user_explicit_memory(
                        session_id=session_id,
                        user_text=payload,
                    )
                    if remember_result.get("stored"):
                        stored_items = remember_result.get("items", [])
                        memory_lines = "\n".join(
                            f"{index}. {item['content']}"
                            for index, item in enumerate(stored_items, 1)
                        )
                        reply = f"我记住了这些对后续有帮助的信息：\n{memory_lines}"
                    else:
                        reply = "这句话里暂时没有需要长期记住的重要信息，所以我先不记录。"
            elif command == "forget":
                if not payload:
                    reply = "您可以告诉我需要忘记哪条内容，例如：忘记我喜欢喝咖啡。"
                else:
                    removed = await remove_active_memory(session_id=session_id, target=payload)
                    reply = (
                        f"我已经忘记：{removed['content']}"
                        if removed
                        else "我暂时没有找到与这条描述匹配的记忆。"
                    )
            elif command == "list":
                active_memories = await list_active_memories(session_id)
                if active_memories:
                    memory_lines = "\n".join(
                        f"{index}. {item['content']}"
                        for index, item in enumerate(active_memories, 1)
                    )
                    reply = f"这是我当前为您记住的内容：\n{memory_lines}"
                else:
                    reply = "当前还没有为您保存的主动记忆。"

            bound_profile = await get_bound_profile(session_id)
            active_memories = active_memories or await list_active_memories(session_id)
        except Exception as e:
            logger.warning("Active memory command failed: %s", e)
            reply = "抱歉，这次处理记忆指令时出了点问题，请稍后再试。"

        # 流式返回记忆命令结果
        if on_chunk:
            full_content.append(reply)
            await on_chunk(reply)

        assistant_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.ASSISTANT.value,
            content=reply,
        )
        db.add(assistant_msg)
        try:
            await add_message_to_memory(
                session_id=session_id,
                role="assistant",
                content=reply,
                metadata={"memory_command": command},
            )
        except Exception as e:
            logger.warning("Failed to persist active-memory reply: %s", e)

        return ChatResponse(
            session_id=session_id,
            message=reply,
            teaching_intent=TeachingIntent(**(session.teaching_intent or {})) if session.teaching_intent else None,
            is_intent_complete=bool((session.teaching_intent or {}).get("is_complete")),
            suggested_actions=[],
            active_memories=active_memories,
            bound_profile=bound_profile,
        )

    await db.execute(
        update(DBChatSession)
        .where(DBChatSession.id == session.id)
        .values(updated_at=datetime.now(timezone.utc))
    )

    # 隐式记忆提取
    try:
        extraction_result = await silently_extract_active_memories(
            session_id=session_id,
            user_text=request.message,
        )
        if extraction_result.get("stored"):
            logger.info(
                "Implicit active memory stored | session_id=%s | count=%s",
                session_id,
                len(extraction_result.get("items", [])),
            )
    except Exception as e:
        logger.warning("Implicit active memory extraction failed: %s", e)

    try:
        profile_updates = await silently_update_long_term_profile(
            user_id=str(user_id) if user_id else None,
            user_text=request.message,
        )
        if profile_updates:
            logger.info(
                "Long-term profile updated | user_id=%s | keys=%s",
                user_id,
                list(profile_updates.keys()),
            )
    except Exception as e:
        logger.warning("Long-term profile extraction failed: %s", e)

    # 记忆上下文
    memory_context = None
    bound_profile = None
    try:
        memory_context = await get_memory_context(
            session_id,
            include_summary=True,
            user_id=str(user_id) if user_id else None,
        )
        bound_profile = memory_context.get("bound_profile") if memory_context else None
    except Exception as e:
        logger.warning(f"Failed to get memory context: {e}")

    # RAG 上下文
    session_rag_context = ""
    cross_session_rag_context = ""
    try:
        user_turn_count = await _get_user_turn_count(db, session.id)
        if settings.SESSION_RAG_ENABLED and user_turn_count >= settings.SESSION_RAG_TRIGGER_TURNS:
            session_rag_context = await rag_service.get_session_augmented_context(
                db=db,
                session_id=session_id,
                query=request.message,
                top_k=settings.SESSION_RAG_TOP_K,
            )
        if (
            user_id
            and settings.CROSS_SESSION_RAG_ENABLED
            and user_turn_count >= settings.SESSION_RAG_TRIGGER_TURNS
        ):
            cross_session_rag_context = await rag_service.get_cross_session_augmented_context(
                db=db,
                user_id=str(user_id),
                current_session_id=session_id,
                query=request.message,
                top_k=settings.CROSS_SESSION_RAG_TOP_K,
            )
    except Exception as e:
        logger.warning("Failed to get RAG context: %s", e)

    persisted_rag_context = _strip_transient_session_rag_blocks(session.rag_context or "")
    rag_context_parts = [persisted_rag_context]
    if session_rag_context:
        rag_context_parts.append(f"{SESSION_RAG_BLOCK_MARKER}\n" + session_rag_context)
    if cross_session_rag_context:
        rag_context_parts.append(f"{CROSS_SESSION_RAG_BLOCK_MARKER}\n" + cross_session_rag_context)
    effective_rag_context = "\n\n".join(part for part in rag_context_parts if part).strip()

    llm_configs = await get_active_llm_configs_for_user(user_id, db)
    initial_state = {
        "messages": [],
        "current_input": request.message,
        "session_id": session_id,
        "teacher_intent": session.teaching_intent or {},
        "rag_context": effective_rag_context,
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
    final_state = initial_state

    # ==============================
    # ✅ 流式运行 LangGraph
    # ==============================
    try:
        if on_chunk:
            async for event in app_graph.astream_events(
                initial_state,
                {"recursion_limit": 10},
                version="v1"
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"].get("chunk")
                    if chunk and hasattr(chunk, "content") and chunk.content:
                        content = chunk.content
                        full_content.append(content)
                        await on_chunk(content)

            # 流完后再获取一次最终状态（保证数据一致）
            final_state = await app_graph.ainvoke(initial_state, {"recursion_limit": 10})
        else:
            final_state = await app_graph.ainvoke(initial_state, {"recursion_limit": 10})

    except Exception as e:
        logger.error("LangGraph execution failed: %s", e)
        raise

    # 后续逻辑完全不变
    new_messages = final_state.get("messages", [])
    latest_reply = "".join(full_content) if full_content else ""
    
    if not latest_reply and new_messages:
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
        if on_chunk:
            await on_chunk(latest_reply)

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

        try:
            turn_index = await _get_user_turn_count(db, session.id)
            await rag_service.add_session_turn(
                db=db,
                session_id=session_id,
                turn_index=turn_index,
                user_message=request.message,
                assistant_message=latest_reply,
                metadata={"source": "chat_round"},
            )
        except Exception as e:
            logger.warning("Failed to index session RAG turn: %s", e)

        try:
            if user_id:
                extracted_memory = await extract_long_term_rag_memory(
                    user_text=request.message,
                    assistant_text=latest_reply,
                )
                if extracted_memory.get("should_store"):
                    await rag_service.add_long_term_memory(
                        db=db,
                        user_id=str(user_id),
                        source_session_id=session_id,
                        turn_index=turn_index,
                        content=extracted_memory.get("memory", ""),
                        metadata={
                            "source": "chat_round_summary",
                            "category": extracted_memory.get("category"),
                            "importance": extracted_memory.get("importance"),
                        },
                    )
        except Exception as e:
            logger.warning("Failed to index long-term cross-session memory: %s", e)

    # 更新会话
    new_intent_dict = final_state.get("teacher_intent", {})
    new_rag_context = final_state.get("rag_context", "")
    new_blueprint = final_state.get("blueprint", {})
    update_values = {}
    if new_intent_dict:
        update_values["teaching_intent"] = new_intent_dict
    sanitized_new_rag_context = _strip_transient_session_rag_blocks(new_rag_context)
    sanitized_persisted_rag_context = _strip_transient_session_rag_blocks(session.rag_context or "")
    if sanitized_new_rag_context and sanitized_new_rag_context != sanitized_persisted_rag_context:
        update_values["rag_context"] = sanitized_new_rag_context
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

    # 构建返回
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
        active_memories=(memory_context or {}).get("active_memories", []),
        bound_profile=bound_profile,
    )