import asyncio
import anyio
import json
import logging
import re
import uuid as _uuid
from datetime import datetime, timezone
from typing import Optional, AsyncGenerator

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import get_graph
from app.entity import ChatResponse, ChatRequest, MessageRole, TeachingIntent
from app.entity.db import DBChatMessage, DBChatSession, DBTeacherProfile
from app.agents.services.rag_service import rag_service
from app.config import settings
from app.database import AsyncSessionLocal
from app.services.knowledge_selection import save_knowledge_selection
from app.agents.services.dialog_service import _derive_session_title, get_or_create_session
from app.agents.services.llm_service import get_active_llm_configs_for_user

logger = logging.getLogger(__name__)
SESSION_RAG_BLOCK_MARKER = "【会话历史检索】"
CROSS_SESSION_RAG_BLOCK_MARKER = "【跨会话历史检索】"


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
            rag_context.find("【知识库检索】"),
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


async def process_graph_chat(
    db: AsyncSession, request: ChatRequest, user_id: Optional[_uuid.UUID] = None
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
    
    session = await get_or_create_session(db, request.session_id, user_id=user_id)
    await save_knowledge_selection(db, session, request, user_id)
    # 只接受当前用户自己上传的附件
    from app.services.upload_utils import filter_owned_file_ids
    request.file_ids = await filter_owned_file_ids(db, user_id, request.file_ids)
    session_id = str(session.id)
    user_id_str = str(user_id) if user_id else "anonymous"
    is_new_session = request.session_id is None

    user_msg = DBChatMessage(
        session_id=session.id,
        role=MessageRole.USER.value,
        content=request.message,
        attachments=request.file_ids or [],
    )
    db.add(user_msg)
    await db.flush()
    await db.commit()
    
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

    
    try:
        await add_message_to_memory(
            session_id=session_id,
            role="user",
            content=request.message,
            metadata={"file_ids": request.file_ids},
        )
    except Exception as e:
        logger.warning(f"Failed to add user message to memory: {e}")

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

        assistant_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.ASSISTANT.value,
            reply_to_id=user_msg.id,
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

    session_rag_context = ""
    cross_session_rag_context = ""
    knowledge_base_context = ""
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
        if request.knowledge_source != "none":
            knowledge_base_context = await rag_service.get_augmented_context(
                db=db,
                query=request.message,
                user_id=str(user_id) if user_id else None,
                library_id=str(request.library_id) if request.library_id else None,
                knowledge_source=request.knowledge_source,
            )
    except Exception as e:
        logger.warning("Failed to get RAG context: %s", e)

    persisted_rag_context = _strip_transient_session_rag_blocks(session.rag_context or "")
    rag_context_parts = [persisted_rag_context]
    if session_rag_context:
        rag_context_parts.append(f"{SESSION_RAG_BLOCK_MARKER}\n" + session_rag_context)
    if cross_session_rag_context:
        rag_context_parts.append(f"{CROSS_SESSION_RAG_BLOCK_MARKER}\n" + cross_session_rag_context)
    if knowledge_base_context:
        rag_context_parts.append(f"【知识库检索】\n{knowledge_base_context}")
    effective_rag_context = "\n\n".join(part for part in rag_context_parts if part).strip()

    llm_configs = await get_active_llm_configs_for_user(user_id, db)
    initial_state = {
        # 历史上下文统一由 Redis memory 提供；DB 仅负责归档存储。
        "messages": [],
        "current_input": request.message,
        "session_id": session_id,
        "teacher_intent": session.teaching_intent or {},
        "rag_context": effective_rag_context,
        "blueprint": session.blueprint or {},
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
        "skill_mode": request.skill_mode,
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

    # 提取思考过程（Supervisor reasoning）
    reasoning_parts = []
    route_reason = final_state.get("route_reason", "")
    if route_reason:
        reasoning_parts.append(route_reason)
    non_stream_reasoning = "\n".join(reasoning_parts) if reasoning_parts else None

    if latest_reply:
        assistant_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.ASSISTANT.value,
            reply_to_id=user_msg.id,
            content=latest_reply,
            reasoning=non_stream_reasoning,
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

    intent_model = TeachingIntent(**new_intent_dict) if new_intent_dict else None
    suggested_actions = []
    current_stage = final_state.get("current_stage", "")
    next_best_action = final_state.get("next_best_action", "")
    plan_steps = final_state.get("plan_steps", [])
    missing_fields = final_state.get("missing_fields", [])
    user_confirmation_required = bool(final_state.get("user_confirmation_required", False))
    tool_summary = final_state.get("tool_summary", "")
    tool_sources = final_state.get("tool_sources", [])

    if final_state.get("blueprint"):
        suggested_actions.append("confirm_blueprint")
    if intent_model and intent_model.is_complete:
        suggested_actions.append("generate_courseware")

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
        tool_summary=tool_summary,
        tool_sources=tool_sources,
        active_memories=(memory_context or {}).get("active_memories", []),
        bound_profile=bound_profile,
    )


async def _save_incomplete_reply(db, session_id, user_message_id, user_id, content, status):
    with anyio.CancelScope(shield=True):
        await db.rollback()
        async with AsyncSessionLocal() as recovery:
            session = await recovery.scalar(select(DBChatSession.id).where(
                DBChatSession.id == _uuid.UUID(session_id), DBChatSession.user_id == user_id,
            ).with_for_update())
            if session is None:
                return
            existing = await recovery.scalar(select(DBChatMessage.id).where(
                DBChatMessage.reply_to_id == _uuid.UUID(user_message_id),
            ))
            if existing:
                return
            recovery.add(DBChatMessage(
                session_id=session, role=MessageRole.ASSISTANT.value,
                reply_to_id=_uuid.UUID(user_message_id), status=status,
                content=content or "本次回复已中断，请重新发送消息。",
            ))
            await recovery.commit()


async def stream_graph_chat(request: ChatRequest, user_id):
    """流生成器拥有数据库会话，断线时保存已向客户端发出的回复。"""
    async with AsyncSessionLocal() as db:
        session_id = None
        message_id = None
        completed = False
        pieces = []
        iterator = process_graph_chat_stream(db, request, user_id)
        try:
            async for event in iterator:
                for line in event.splitlines():
                    if not line.startswith("data: "):
                        continue
                    payload = json.loads(line[6:])
                    if payload.get("type") == "session":
                        session_id = payload["session_id"]
                        message_id = payload["message_id"]
                    elif payload.get("type") == "chunk":
                        pieces.append(payload.get("content", ""))
                    elif payload.get("type") == "final":
                        completed = True
                yield event
            if session_id and not completed:
                await _save_incomplete_reply(db, session_id, message_id, user_id, "".join(pieces), "failed")
        except (asyncio.CancelledError, GeneratorExit):
            if session_id and not completed:
                await _save_incomplete_reply(db, session_id, message_id, user_id, "".join(pieces), "interrupted")
            raise
        except Exception:
            logger.exception("流式对话执行失败")
            if session_id and not completed:
                await _save_incomplete_reply(db, session_id, message_id, user_id, "".join(pieces), "failed")
            yield f"data: {json.dumps({'type': 'error', 'content': '对话生成失败，请稍后重试。'})}\n\n"
        finally:
            with anyio.CancelScope(shield=True):
                await iterator.aclose()


async def process_graph_chat_stream(
    db: AsyncSession, request: ChatRequest, user_id: Optional[_uuid.UUID] = None
) -> AsyncGenerator[str, None]:
    command, _ = _extract_memory_command(request.message)
    if command:
        response = await process_graph_chat(db, request, user_id)
        await db.commit()
        yield f"data: {json.dumps({'type': 'chunk', 'content': response.message})}\n\n"
        yield f"data: {json.dumps({'type': 'final', 'data': response.model_dump(mode='json')})}\n\n"
        return

    from app.agents.services.memory_service import (
        ensure_session_exists,
        add_message_to_memory,
        get_memory_context,
        check_and_summarize,
        bind_profile_to_session,
        get_bound_profile,
        silently_extract_active_memories,
        extract_long_term_rag_memory,
    )

    session = await get_or_create_session(db, request.session_id, user_id=user_id)
    await save_knowledge_selection(db, session, request, user_id)
    # 只接受当前用户自己上传的附件
    from app.services.upload_utils import filter_owned_file_ids
    request.file_ids = await filter_owned_file_ids(db, user_id, request.file_ids)
    session_id = str(session.id)
    user_id_str = str(user_id) if user_id else "anonymous"
    is_new_session = request.session_id is None

    user_msg = DBChatMessage(
        session_id=session.id,
        role=MessageRole.USER.value,
        content=request.message,
        attachments=request.file_ids or [],
    )
    db.add(user_msg)
    await db.flush()
    await db.commit()
    yield f"data: {json.dumps({'type': 'session', 'session_id': session_id, 'message_id': str(user_msg.id)})}\n\n"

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

    try:
        extraction_result = await silently_extract_active_memories(
            session_id=session_id,
            user_text=request.message,
        )
        if extraction_result.get("stored"):
            logger.info("Implicit active memory stored")
    except Exception as e:
        logger.warning("Implicit active memory extraction failed: %s", e)

    memory_context = None
    bound_profile = None
    try:
        memory_context = await get_memory_context(session_id, include_summary=True)
        bound_profile = memory_context.get("bound_profile") if memory_context else None
    except Exception:
        pass

    session_rag_context = ""
    cross_session_rag_context = ""
    knowledge_base_context = ""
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
        if request.knowledge_source != "none":
            knowledge_base_context = await rag_service.get_augmented_context(
                db=db,
                query=request.message,
                user_id=str(user_id) if user_id else None,
                library_id=str(request.library_id) if request.library_id else None,
                knowledge_source=request.knowledge_source,
            )
    except Exception as e:
        logger.warning("Failed to get RAG context: %s", e)

    persisted_rag_context = _strip_transient_session_rag_blocks(session.rag_context or "")
    rag_context_parts = [persisted_rag_context]
    if session_rag_context:
        rag_context_parts.append(f"{SESSION_RAG_BLOCK_MARKER}\n" + session_rag_context)
    if cross_session_rag_context:
        rag_context_parts.append(f"{CROSS_SESSION_RAG_BLOCK_MARKER}\n" + cross_session_rag_context)
    if knowledge_base_context:
        rag_context_parts.append(f"【知识库检索】\n{knowledge_base_context}")
    effective_rag_context = "\n\n".join(part for part in rag_context_parts if part).strip()

    llm_configs = await get_active_llm_configs_for_user(user_id, db)
    initial_state = {
        "messages": [],
        "current_input": request.message,
        "session_id": session_id,
        "teacher_intent": session.teaching_intent or {},
        "rag_context": effective_rag_context,
        "blueprint": session.blueprint or {},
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
        "skill_mode": request.skill_mode,
    }

    await db.commit()
    app_graph = get_graph()
    final_state = initial_state
    
    llm_accumulators = {}
    yielded_reply_lens = {}
    final_reasonings_by_run = {}
    custom_content_accumulators = {}
    custom_reply_lens = {}
    try:
        event_count = 0
        async for event in app_graph.astream_events(initial_state, version="v2", config={"recursion_limit": 10}):
            kind = event["event"]
            run_id = event["run_id"]
            event_count += 1
            
            # 调试：记录每种事件类型
            if kind in ("on_chat_model_start", "on_chat_model_end", "on_chain_start", "on_chain_end"):
                logger.info("Stream event #%d | kind=%s | name=%s | run_id=%s", event_count, kind, event.get("name", ""), run_id[:8])
            
            if kind == "on_chat_model_stream":
                chunk = event["data"]["chunk"]
                chunk_text = chunk.content if hasattr(chunk, "content") else ""
                # 每个 run_id 只打印前 3 条 chunk 日志，避免日志刷屏
                chunk_log_count = llm_accumulators.get(f"_log_{run_id}", 0)
                if chunk_log_count < 3:
                    logger.info("Stream chunk #%d | run_id=%s | content_len=%d | preview=%s",
                                event_count, run_id[:8], len(chunk_text), repr(chunk_text[:80]) if chunk_text else "(empty)")
                    llm_accumulators[f"_log_{run_id}"] = chunk_log_count + 1
                if hasattr(chunk, "content") and chunk.content:
                    if run_id not in llm_accumulators:
                        llm_accumulators[run_id] = ""
                        yielded_reply_lens[run_id] = 0
                        
                    llm_accumulators[run_id] += chunk.content
                    current_text = llm_accumulators[run_id]
                    
                    try:
                        reply_match = re.search(r'"reply_to_user"\s*:\s*"((?:[^"\\]|\\.)*)', current_text)
                        if reply_match:
                            reply_str = reply_match.group(1).replace('\\"', '"').replace('\\n', '\n').replace('\\t', '\t')
                            if len(reply_str) > yielded_reply_lens[run_id]:
                                new_reply = reply_str[yielded_reply_lens[run_id]:]
                                yielded_reply_lens[run_id] = len(reply_str)
                                yield f"data: {json.dumps({'type': 'chunk', 'content': new_reply})}\n\n"
                    except Exception:
                        pass
            elif kind == "on_custom_event":
                event_name = event.get("name")
                event_data = event.get("data") or {}
                if event_name == "interviewer_reasoning":
                    reasoning_delta = event_data.get("content", "")
                    if reasoning_delta:
                        if run_id not in final_reasonings_by_run:
                            final_reasonings_by_run[run_id] = ""
                        final_reasonings_by_run[run_id] += reasoning_delta
                        yield f"data: {json.dumps({'type': 'reasoning', 'content': reasoning_delta})}\n\n"
                elif event_name == "interviewer_content":
                    content_delta = event_data.get("content", "")
                    if content_delta:
                        if run_id not in custom_content_accumulators:
                            custom_content_accumulators[run_id] = ""
                            custom_reply_lens[run_id] = 0
                        custom_content_accumulators[run_id] += content_delta
                        current_text = custom_content_accumulators[run_id]
                        try:
                            # 使用正则匹配 reply_to_user 的值。
                            # ((?:[^"\\]|\\.)*) 会精准匹配到该字段字符串结束（或流式截断）为止，不会匹配到后面的 updated_intent
                            reply_match = re.search(r'"reply_to_user"\s*:\s*"((?:[^"\\]|\\.)*)', current_text)
                            if reply_match:
                                raw_str = reply_match.group(1)
                                try:
                                    # 核心修复：补全双引号，利用标准的 json 库来做反转义。
                                    # 它可以完美解析 LaTeX 的 \\，\n，\t 以及 \uXXXX 字符。
                                    # strict=False 允许解析 LLM 偶尔生成的非法换行符。
                                    reply_str = json.loads(f'"{raw_str}"', strict=False)
                                    
                                    if len(reply_str) > custom_reply_lens[run_id]:
                                        new_reply = reply_str[custom_reply_lens[run_id]:]
                                        custom_reply_lens[run_id] = len(reply_str)
                                        # 确保不发送空 chunk
                                        if new_reply:
                                            yield f"data: {json.dumps({'type': 'chunk', 'content': new_reply})}\n\n"
                                except json.JSONDecodeError:
                                    # 如果由于流式输出截断，导致转义字符只输出了一半（例如 "hello \n wor\"），
                                    # json.loads 会报错。此时只需 pass 忽略，等待下一个 chunk 补全即可。
                                    pass
                        except Exception:
                            pass
            if kind == "on_chain_end" and len(event.get("parent_ids", [])) == 0 and event.get("name") == "LangGraph":
                final_state = event["data"].get("output") or initial_state
    except Exception as e:
        logger.error("LangGraph streaming execution failed: %s", e)
        yield f"data: {json.dumps({'type': 'error', 'content': '对话生成失败，请稍后重试。'})}\n\n"
        return

    new_messages = final_state.get("messages", [])
    latest_reply = ""
    if new_messages:
        last_msg = new_messages[-1]
        if hasattr(last_msg, "content"):
            latest_reply = last_msg.content
        elif isinstance(last_msg, dict):
            latest_reply = last_msg.get("content", "")

    final_reasoning_str = "\n".join(r for r in final_reasonings_by_run.values() if r)

    if latest_reply:
        assistant_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.ASSISTANT.value,
            reply_to_id=user_msg.id,
            content=latest_reply,
            reasoning=final_reasoning_str or None,
        )
        db.add(assistant_msg)
        try:
            await add_message_to_memory(
                session_id=session_id,
                role="assistant",
                content=latest_reply,
            )
            await check_and_summarize(session_id)
        except Exception:
            pass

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
        except Exception:
            pass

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
    await db.commit()

    intent_model = TeachingIntent(**new_intent_dict) if new_intent_dict else None
    suggested_actions = []
    if final_state.get("blueprint"):
        suggested_actions.append("confirm_blueprint")
    if intent_model and intent_model.is_complete:
        suggested_actions.append("generate_courseware")

    final_response = ChatResponse(
        session_id=str(session.id),
        message=latest_reply or "（系统处理中没有返回新的文本消息）",
        teaching_intent=intent_model,
        is_intent_complete=intent_model.is_complete if intent_model else False,
        suggested_actions=suggested_actions,
        current_stage=final_state.get("current_stage", ""),
        next_best_action=final_state.get("next_best_action", ""),
        plan_steps=final_state.get("plan_steps", []),
        missing_fields=final_state.get("missing_fields", []),
        user_confirmation_required=bool(final_state.get("user_confirmation_required", False)),
        tool_summary=final_state.get("tool_summary", ""),
        tool_sources=final_state.get("tool_sources", []),
        active_memories=(memory_context or {}).get("active_memories", []),
        bound_profile=bound_profile,
    )

    yield f"data: {json.dumps({'type': 'final', 'data': final_response.model_dump(mode='json')})}\n\n"
