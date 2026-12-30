import asyncio
import anyio
import json
import logging
import re
import uuid as _uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, AsyncGenerator

from fastapi import HTTPException
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents import get_graph
from app.entity import ChatResponse, ChatRequest, MessageRole, TeachingIntent
from app.entity.db import DBChatMessage, DBChatSession, DBPersonalLibrary, DBTeacherProfile
from app.agents.services import memory_service
from app.agents.services.rag_service import rag_service
from app.config import settings
from app.database import AsyncSessionLocal
from app.services.background_jobs import background_jobs
from app.services.knowledge_selection import save_knowledge_selection
from app.services.upload_utils import filter_owned_file_ids
from app.agents.services.dialog_service import get_or_create_session, refreshed_session_title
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


async def _enforce_daily_quota(db: AsyncSession, user_id: _uuid.UUID) -> None:
    """限制每个用户 24 小时内发送的消息数，防止开放注册后被刷模型额度。"""
    limit = settings.CHAT_DAILY_LIMIT_PER_USER
    if limit <= 0:
        return
    used = await db.scalar(
        select(func.count(DBChatMessage.id))
        .join(DBChatSession, DBChatMessage.session_id == DBChatSession.id)
        .where(
            DBChatSession.user_id == user_id,
            DBChatMessage.role == MessageRole.USER.value,
            DBChatMessage.created_at >= datetime.now(timezone.utc) - timedelta(hours=24),
        )
    )
    if used >= limit:
        raise HTTPException(status_code=429, detail=f"24 小时内最多发送 {limit} 条消息，请稍后再试")


async def validate_chat_request(db: AsyncSession, request: ChatRequest, user_id: _uuid.UUID) -> None:
    """开始生成前校验会话与知识库归属，并结束事务，避免生成期间占用请求的数据库连接。"""
    if request.library_id and request.knowledge_source in ("personal", "all"):
        library = await db.scalar(select(DBPersonalLibrary.id).where(
            DBPersonalLibrary.id == request.library_id, DBPersonalLibrary.user_id == user_id,
        ))
        if library is None:
            raise HTTPException(status_code=404, detail="知识库不存在")
    if request.session_id:
        try:
            session_id = _uuid.UUID(request.session_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="无效的会话 ID")
        owned = await db.scalar(select(DBChatSession.id).where(
            DBChatSession.id == session_id, DBChatSession.user_id == user_id,
        ))
        if owned is None:
            raise HTTPException(status_code=404, detail="会话不存在")
    await _enforce_daily_quota(db, user_id)
    await db.commit()


async def process_graph_chat(request: ChatRequest, user_id: _uuid.UUID) -> ChatResponse:
    """非流式入口：执行与流式相同的流程，只返回最终结果。"""
    events = _chat_events(request, user_id)
    try:
        async for event in events:
            if event["type"] == "final":
                return event["data"]
            if event["type"] == "error":
                raise RuntimeError(event["content"])
    finally:
        with anyio.CancelScope(shield=True):
            await events.aclose()
    raise RuntimeError("对话未返回结果")


async def stream_graph_chat(request: ChatRequest, user_id: _uuid.UUID) -> AsyncGenerator[str, None]:
    """流式入口：把对话事件编码为 SSE。"""
    events = _chat_events(request, user_id)
    try:
        async for event in events:
            if event["type"] == "final":
                event = {**event, "data": event["data"].model_dump(mode="json")}
            yield f"data: {json.dumps(event)}\n\n"
    finally:
        with anyio.CancelScope(shield=True):
            await events.aclose()


async def _chat_events(request: ChatRequest, user_id: _uuid.UUID) -> AsyncGenerator[dict, None]:
    """拥有数据库会话；断线或失败时保存已向客户端发出的回复。"""
    async with AsyncSessionLocal() as db:
        session_id = None
        message_id = None
        completed = False
        pieces = []
        turn = _run_chat_turn(db, request, user_id)
        try:
            async for event in turn:
                if event["type"] == "session":
                    session_id = event["session_id"]
                    message_id = event["message_id"]
                elif event["type"] == "chunk":
                    pieces.append(event["content"])
                elif event["type"] == "final":
                    completed = True
                yield event
        except (asyncio.CancelledError, GeneratorExit):
            if session_id and not completed:
                await _save_incomplete_reply(db, session_id, message_id, user_id, "".join(pieces), "interrupted")
            raise
        except Exception:
            logger.exception("对话执行失败")
            if session_id and not completed:
                await _save_incomplete_reply(db, session_id, message_id, user_id, "".join(pieces), "failed")
            yield {"type": "error", "content": "对话生成失败，请稍后重试。"}
        finally:
            with anyio.CancelScope(shield=True):
                await turn.aclose()


class _ReplyExtractor:
    """从流式输出的 JSON 中增量取出 reply_to_user，按模型调用（run_id）分别累计。"""

    _REPLY = re.compile(r'"reply_to_user"\s*:\s*"((?:[^"\\]|\\.)*)')

    def __init__(self):
        self._texts: dict[str, str] = {}
        self._sent: dict[str, int] = {}

    def feed(self, run_id: str, delta) -> str:
        if not isinstance(delta, str) or not delta:
            return ""
        self._texts[run_id] = self._texts.get(run_id, "") + delta
        match = self._REPLY.search(self._texts[run_id])
        if not match:
            return ""
        try:
            # 用标准 json 反转义，兼容 LaTeX 的 \\、\n 和 \uXXXX；strict=False 容忍模型直接输出的换行
            reply = json.loads(f'"{match.group(1)}"', strict=False)
        except json.JSONDecodeError:
            return ""  # 转义序列只到了一半，等下一段
        if reply and "\ud800" <= reply[-1] <= "\udbff":
            reply = reply[:-1]  # 表情等字符的 \uXXXX 代理对只到了前一半
        sent = self._sent.get(run_id, 0)
        self._sent[run_id] = max(sent, len(reply))
        return reply[sent:]


async def _prepare_session_memory(db, session, request: ChatRequest, user_id, is_new_session: bool) -> None:
    """登记 Redis 会话、绑定身份卡并写入用户消息；Redis 不可用时降级。"""
    session_id = str(session.id)
    try:
        await memory_service.ensure_session_exists(
            session_id=session_id,
            user_id=str(user_id),
            metadata={
                "title": session.title,
                "created_at": session.created_at.isoformat() if session.created_at else None,
            },
        )
        if is_new_session:
            profile = await _resolve_bound_profile_summary(db, user_id, request.selected_profile_id)
            if profile:
                await memory_service.bind_profile_to_session(session_id, profile)
    except Exception as exc:
        logger.warning("Redis memory system unavailable: %s", exc)
    await _remember_message(session_id, "user", request.message, {"file_ids": request.file_ids})


async def _remember_message(session_id: str, role: str, content: str, metadata: dict | None = None) -> None:
    try:
        await memory_service.add_message_to_memory(
            session_id=session_id, role=role, content=content, metadata=metadata,
        )
    except Exception as exc:
        logger.warning("Failed to add %s message to memory: %s", role, exc)


async def _run_memory_command(command: str, payload: str, session_id: str) -> tuple[str, list, Optional[dict]]:
    """执行“记住 / 忘记 / 查看记忆”，返回 (回复, 主动记忆, 绑定身份卡)。"""
    memories: list = []
    try:
        if command == "remember":
            if not payload:
                reply = "您可以直接告诉我需要记住什么，例如：记住我喜欢喝咖啡。"
            else:
                result = await memory_service.remember_user_explicit_memory(session_id=session_id, user_text=payload)
                if result.get("stored"):
                    lines = "\n".join(f"{i}. {item['content']}" for i, item in enumerate(result.get("items", []), 1))
                    reply = f"我记住了这些对后续有帮助的信息：\n{lines}"
                else:
                    reply = "这句话里暂时没有需要长期记住的重要信息，所以我先不记录。"
        elif command == "forget":
            if not payload:
                reply = "您可以告诉我需要忘记哪条内容，例如：忘记我喜欢喝咖啡。"
            else:
                removed = await memory_service.remove_active_memory(session_id=session_id, target=payload)
                reply = f"我已经忘记：{removed['content']}" if removed else "我暂时没有找到与这条描述匹配的记忆。"
        else:
            memories = await memory_service.list_active_memories(session_id)
            if memories:
                lines = "\n".join(f"{i}. {item['content']}" for i, item in enumerate(memories, 1))
                reply = f"这是我当前为您记住的内容：\n{lines}"
            else:
                reply = "当前还没有为您保存的主动记忆。"
        bound_profile = await memory_service.get_bound_profile(session_id)
        memories = memories or await memory_service.list_active_memories(session_id)
        return reply, memories, bound_profile
    except Exception as exc:
        logger.warning("Active memory command failed: %s", exc)
        return "抱歉，这次处理记忆指令时出了点问题，请稍后再试。", [], None


async def _learn_from_user_message(session_id: str, user_id, text: str, llm_configs) -> None:
    """从用户消息提取本会话主动记忆和跨会话长期画像，供后续轮次使用。"""
    results = await asyncio.gather(
        memory_service.silently_extract_active_memories(
            session_id=session_id, user_text=text, llm_configs=llm_configs,
        ),
        memory_service.silently_update_long_term_profile(
            user_id=str(user_id), user_text=text, llm_configs=llm_configs,
        ),
        return_exceptions=True,
    )
    for label, result in zip(("主动记忆", "长期画像"), results):
        if isinstance(result, Exception):
            logger.warning("%s提取失败: %s", label, result)


async def _load_memory_context(session_id: str, user_id) -> Optional[dict]:
    try:
        return await memory_service.get_memory_context(session_id, include_summary=True, user_id=str(user_id))
    except Exception as exc:
        logger.warning("Failed to get memory context: %s", exc)
        return None


async def _build_rag_context(db, session, request: ChatRequest, user_id) -> str:
    """合并会话已有资料、会话历史、跨会话记忆和知识库检索结果。"""
    session_id = str(session.id)
    parts = [_strip_transient_session_rag_blocks(session.rag_context or "")]
    try:
        if await _get_user_turn_count(db, session.id) >= settings.SESSION_RAG_TRIGGER_TURNS:
            if settings.SESSION_RAG_ENABLED:
                history = await rag_service.get_session_augmented_context(
                    db=db, session_id=session_id, query=request.message, top_k=settings.SESSION_RAG_TOP_K,
                )
                if history:
                    parts.append(f"{SESSION_RAG_BLOCK_MARKER}\n{history}")
            if settings.CROSS_SESSION_RAG_ENABLED:
                cross = await rag_service.get_cross_session_augmented_context(
                    db=db, user_id=str(user_id), current_session_id=session_id,
                    query=request.message, top_k=settings.CROSS_SESSION_RAG_TOP_K,
                )
                if cross:
                    parts.append(f"{CROSS_SESSION_RAG_BLOCK_MARKER}\n{cross}")
        if request.knowledge_source != "none":
            knowledge = await rag_service.get_augmented_context(
                db=db, query=request.message, user_id=str(user_id),
                library_id=str(request.library_id) if request.library_id else None,
                knowledge_source=request.knowledge_source,
            )
            if knowledge:
                parts.append(f"【知识库检索】\n{knowledge}")
    except Exception as exc:
        logger.warning("Failed to get RAG context: %s", exc)
    return "\n\n".join(part for part in parts if part).strip()


def _initial_state(session, request: ChatRequest, rag_context: str, memory_context, llm_configs) -> dict:
    return {
        # 历史上下文统一由 Redis memory 提供；DB 仅负责归档存储。
        "messages": [],
        "current_input": request.message,
        "session_id": str(session.id),
        "teacher_intent": session.teaching_intent or {},
        "rag_context": rag_context,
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


def _latest_reply(state: dict) -> str:
    messages = state.get("messages") or []
    if not messages:
        return ""
    last = messages[-1]
    return last.get("content", "") if isinstance(last, dict) else getattr(last, "content", "")


def _session_updates(session, state: dict) -> dict:
    """根据图的最终状态计算需要写回会话的字段。"""
    values = {}
    rag_context = _strip_transient_session_rag_blocks(state.get("rag_context", ""))
    if rag_context and rag_context != _strip_transient_session_rag_blocks(session.rag_context or ""):
        values["rag_context"] = rag_context
    if state.get("blueprint"):
        values["blueprint"] = state["blueprint"]
    if state.get("teacher_intent"):
        title = refreshed_session_title(session, state["teacher_intent"])
        if title:
            values["title"] = title
        values["teaching_intent"] = session.teaching_intent = state["teacher_intent"]
    return values


async def _index_completed_turn(session_id: str, user_id, turn_index: int, message: str, reply: str, llm_configs) -> None:
    """回复送达后的记忆归档，在后台使用独立的数据库会话；任何一步失败都不影响已保存的回复。"""
    try:
        await memory_service.check_and_summarize(session_id, llm_configs=llm_configs)
    except Exception as exc:
        logger.warning("Failed to check and summarize: %s", exc)

    try:
        async with AsyncSessionLocal() as db:
            await rag_service.add_session_turn(
                db=db, session_id=session_id, turn_index=turn_index,
                user_message=message, assistant_message=reply, metadata={"source": "chat_round"},
            )
            await db.commit()

        extracted = await memory_service.extract_long_term_rag_memory(
            user_text=message, assistant_text=reply, llm_configs=llm_configs,
        )
        if extracted.get("should_store"):
            async with AsyncSessionLocal() as db:
                await rag_service.add_long_term_memory(
                    db=db, user_id=str(user_id), source_session_id=session_id, turn_index=turn_index,
                    content=extracted.get("memory", ""),
                    metadata={
                        "source": "chat_round_summary",
                        "category": extracted.get("category"),
                        "importance": extracted.get("importance"),
                    },
                )
                await db.commit()
    except Exception as exc:
        logger.warning("Failed to index conversation memory: %s", exc)


async def _run_chat_turn(
    db: AsyncSession, request: ChatRequest, user_id: _uuid.UUID
) -> AsyncGenerator[dict, None]:
    """执行一轮对话，流式与非流式共用。

    依次产出 session、reasoning / chunk、final 事件；失败直接抛出，由 _chat_events 统一处理。
    """
    is_new_session = request.session_id is None
    session = await get_or_create_session(db, request.session_id, user_id=user_id)
    await save_knowledge_selection(db, session, request, user_id)
    # 只接受当前用户自己上传的附件
    request.file_ids = await filter_owned_file_ids(db, user_id, request.file_ids)
    llm_configs = await get_active_llm_configs_for_user(user_id, db)
    user_msg = DBChatMessage(
        session_id=session.id, role=MessageRole.USER.value,
        content=request.message, attachments=request.file_ids or [],
    )
    db.add(user_msg)
    # 子表插入不会触发会话的 onupdate
    await db.execute(update(DBChatSession).where(DBChatSession.id == session.id).values(
        updated_at=datetime.now(timezone.utc),
    ))
    await db.commit()
    session_id, message_id = str(session.id), user_msg.id
    yield {"type": "session", "session_id": session_id, "message_id": str(message_id)}

    await _prepare_session_memory(db, session, request, user_id, is_new_session)

    command, payload = _extract_memory_command(request.message)
    if command:
        reply, memories, bound_profile = await _run_memory_command(command, payload, session_id)
        db.add(DBChatMessage(
            session_id=session.id, role=MessageRole.ASSISTANT.value, reply_to_id=message_id, content=reply,
        ))
        await db.commit()
        await _remember_message(session_id, "assistant", reply, {"memory_command": command})
        intent = TeachingIntent(**session.teaching_intent) if session.teaching_intent else None
        yield {"type": "chunk", "content": reply}
        yield {"type": "final", "data": ChatResponse(
            session_id=session_id, message=reply, teaching_intent=intent,
            is_intent_complete=bool(intent and intent.is_complete),
            active_memories=memories, bound_profile=bound_profile,
        )}
        return

    # 结束读事务，模型调用期间不占用数据库连接
    await db.commit()
    # 本轮输入已在提示词中，提取结果只影响后续轮次，因此与回复并行，不拖慢首字
    learning = background_jobs.submit(
        f"learn:{session_id}", lambda: _learn_from_user_message(session_id, user_id, request.message, llm_configs),
    )
    memory_context = await _load_memory_context(session_id, user_id)
    rag_context = await _build_rag_context(db, session, request, user_id)
    state = _initial_state(session, request, rag_context, memory_context, llm_configs)
    await db.commit()

    final_state = state
    replies = _ReplyExtractor()
    reasoning_by_run: dict[str, str] = {}
    async for event in get_graph().astream_events(state, version="v2", config={"recursion_limit": 10}):
        kind, run_id, data = event["event"], event["run_id"], event.get("data") or {}
        content = ""
        if kind == "on_chat_model_stream":
            content = getattr(data.get("chunk"), "content", "")
        elif kind == "on_custom_event" and event.get("name") == "interviewer_content":
            content = data.get("content", "")
        elif kind == "on_custom_event" and event.get("name") == "interviewer_reasoning":
            if data.get("content"):
                reasoning_by_run[run_id] = reasoning_by_run.get(run_id, "") + data["content"]
                yield {"type": "reasoning", "content": data["content"]}
        elif kind == "on_chain_end" and event.get("name") == "LangGraph" and not event.get("parent_ids"):
            final_state = data.get("output") or state
        delta = replies.feed(run_id, content)
        if delta:
            yield {"type": "chunk", "content": delta}

    reply = _latest_reply(final_state)
    if reply:
        db.add(DBChatMessage(
            session_id=session.id, role=MessageRole.ASSISTANT.value, reply_to_id=message_id,
            content=reply, reasoning="\n".join(reasoning_by_run.values()) or None,
        ))
    values = _session_updates(session, final_state)
    if values:
        await db.execute(update(DBChatSession).where(DBChatSession.id == session.id).values(**values))
    await db.commit()
    active_memories = (memory_context or {}).get("active_memories", [])
    if reply:
        await _remember_message(session_id, "assistant", reply)
        turn_index = await _get_user_turn_count(db, session.id)
        await db.commit()
        # 摘要、向量化和长期记忆提炼较慢，回复送达后在后台按轮次依次执行
        background_jobs.submit(f"index:{session_id}", lambda: _index_completed_turn(
            session_id, user_id, turn_index, request.message, reply, llm_configs,
        ))
    # 提取通常早于回复完成，此时把刚记住的内容一并返回；没完成也不等
    if learning.done():
        try:
            active_memories = await memory_service.list_active_memories(session_id)
        except Exception as exc:
            logger.warning("Failed to list active memories: %s", exc)

    intent = TeachingIntent(**final_state["teacher_intent"]) if final_state.get("teacher_intent") else None
    suggested_actions = []
    if final_state.get("blueprint"):
        suggested_actions.append("confirm_blueprint")
    if intent and intent.is_complete:
        suggested_actions.append("generate_courseware")
    yield {"type": "final", "data": ChatResponse(
        session_id=session_id,
        message=reply or "（系统处理中没有返回新的文本消息）",
        teaching_intent=intent,
        is_intent_complete=bool(intent and intent.is_complete),
        suggested_actions=suggested_actions,
        current_stage=final_state.get("current_stage", ""),
        next_best_action=final_state.get("next_best_action", ""),
        plan_steps=final_state.get("plan_steps", []),
        missing_fields=final_state.get("missing_fields", []),
        user_confirmation_required=bool(final_state.get("user_confirmation_required", False)),
        tool_summary=final_state.get("tool_summary", ""),
        tool_sources=final_state.get("tool_sources", []),
        active_memories=active_memories,
        bound_profile=(memory_context or {}).get("bound_profile"),
    )}
