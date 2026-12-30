"""
记忆系统集成服务

将 Redis 记忆系统集成到现有的对话流程中。

需要调用大模型的函数都把 llm_configs 设为必填：使用用户自己配置的模型，未配置时才用服务器默认模型。
"""
import logging
from functools import partial
from typing import Optional, List, Dict, Any

from app.services.redis_service import get_redis
from app.agents.memory import MemoryManager, RedisMemoryBackend
from app.agents.services.llm_service import use_llm_service
from app.config import settings

logger = logging.getLogger(__name__)

_memory_backend: Optional[RedisMemoryBackend] = None
_memory_manager: Optional[MemoryManager] = None


async def get_memory_backend() -> RedisMemoryBackend:
    """获取记忆后端实例（单例）"""
    global _memory_backend
    if _memory_backend is None:
        redis_client = await get_redis()
        _memory_backend = RedisMemoryBackend(redis_client)
    return _memory_backend


async def get_memory_manager() -> MemoryManager:
    """获取记忆管理器实例（单例）"""
    global _memory_manager
    if _memory_manager is None:
        redis_client = await get_redis()
        _memory_manager = MemoryManager(redis_client)
    return _memory_manager


async def ensure_session_exists(
    session_id: str,
    user_id: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """
    确保会话存在，不存在则创建
    
    Args:
        session_id: 会话ID
        user_id: 用户ID
        metadata: 元数据
        
    Returns:
        是否是新创建的会话
    """
    manager = await get_memory_manager()
    
    is_valid = await manager.is_session_valid(session_id, user_id)
    if is_valid:
        await manager.touch_session(session_id)
        return False
    
    await manager.create_session_with_memory(
        user_id=user_id,
        session_id=session_id,
        metadata=metadata,
    )
    return True


async def add_message_to_memory(
    session_id: str,
    role: str,
    content: str,
    metadata: Optional[Dict[str, Any]] = None,
    *,
    llm_configs: Optional[Dict[str, Any]],
) -> int:
    """
    添加消息到记忆系统
    
    Args:
        session_id: 会话ID
        role: 角色
        content: 内容
        metadata: 元数据
        
    Returns:
        当前消息数量
    """
    manager = await get_memory_manager()
    count, summary_info = await manager.add_message(
        session_id=session_id,
        role=role,
        content=content,
        metadata=metadata,
        summary_generator=partial(_generate_llm_summary, llm_configs=llm_configs),
    )
    if summary_info:
        logger.info(
            "Session %s compacted memory automatically | summarized_messages=%s",
            session_id,
            summary_info.get("message_count", 0),
        )
    return count


async def get_memory_context(
    session_id: str,
    include_summary: bool = True,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    获取记忆上下文
    
    Args:
        session_id: 会话ID
        include_summary: 是否包含摘要
        
    Returns:
        记忆上下文
    """
    manager = await get_memory_manager()
    return await manager.get_context(
        session_id=session_id,
        include_summary=include_summary,
        user_id=user_id,
    )


async def add_active_memory(
    session_id: str,
    content: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    manager = await get_memory_manager()
    return await manager.add_active_memory(session_id, content, metadata=metadata)


async def _list_active_memory_contents(session_id: str) -> List[str]:
    items = await list_active_memories(session_id)
    return [str(item.get("content", "")).strip() for item in items if str(item.get("content", "")).strip()]


async def store_explicit_active_memory(
    session_id: str,
    user_text: str,
) -> Dict[str, Any]:
    """
    用户显式要求“记住”的内容，无条件保存。
    """
    content = (user_text or "").strip()
    if not content:
        return {"stored": False, "items": []}

    existing_contents = await _list_active_memory_contents(session_id)
    if content in existing_contents:
        memories = await list_active_memories(session_id)
        matched = next((item for item in memories if item.get("content") == content), None)
        return {"stored": True, "items": [matched] if matched else [], "duplicate": True}

    stored = await add_active_memory(
        session_id=session_id,
        content=content,
        metadata={
            "source": "user_explicit_force",
            "importance": "high",
            "raw_text": user_text,
        },
    )
    return {"stored": True, "items": [stored], "duplicate": False}


async def extract_active_memory_items(
    user_text: str, *, llm_configs: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    使用大模型从用户显式“记住”指令中提取真正值得保存的主动记忆。

    仅提取相对稳定、会在后续会话中持续有价值的信息：
    - 个人背景信息
    - 偏好/禁忌
    - 操作习惯、交流习惯
    - 长期约束或固定工作方式
    """
    prompt_messages = [
        {
            "role": "system",
            "content": (
                "你是一个用户主动记忆提取器。"
                "请判断用户这句话里是否包含值得长期记住的信息。"
                "只保留对未来对话持续有帮助的稳定信息，例如个人资料、偏好、习惯、长期约束、工作方式。"
                "不要记录临时任务、一次性需求、当前轮上下文、空泛表达。"
                "返回 JSON，格式为："
                '{"should_store": true, "reason": "简短原因", "items": [{"content": "归一化后的记忆内容", "category": "profile|preference|habit|workflow|constraint", "importance": "high|medium"}]}'
                "如果没有重要信息，则返回："
                '{"should_store": false, "reason": "为什么不该记录", "items": []}'
            ),
        },
        {"role": "user", "content": user_text},
    ]

    try:
        async with use_llm_service(llm_configs) as llm:
            result = await llm.extract_json(prompt_messages, temperature=0.1)
    except Exception as exc:
        logger.warning("Active memory extraction failed, skip storing | error=%s", exc)
        return {"should_store": False, "reason": "extract_failed", "items": []}

    should_store = bool(result.get("should_store"))
    items = result.get("items") or []
    normalized_items = []
    for item in items:
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        normalized_items.append(
            {
                "content": content,
                "category": str(item.get("category", "preference")).strip() or "preference",
                "importance": str(item.get("importance", "medium")).strip() or "medium",
            }
        )

    return {
        "should_store": should_store and bool(normalized_items),
        "reason": str(result.get("reason", "")).strip(),
        "items": normalized_items,
    }


async def remember_user_explicit_memory(
    session_id: str,
    user_text: str,
) -> Dict[str, Any]:
    """
    用户显式要求“记住”的内容，无条件保存。
    """
    return await store_explicit_active_memory(session_id=session_id, user_text=user_text)


async def silently_extract_active_memories(
    session_id: str,
    user_text: str,
    *,
    llm_configs: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    对非显式“记住”用户输入进行静默提取，只在包含稳定重要信息时保存。
    """
    extraction = await extract_active_memory_items(user_text, llm_configs=llm_configs)
    if not extraction.get("should_store"):
        return {
            "stored": False,
            "reason": extraction.get("reason", ""),
            "items": [],
        }

    existing_contents = set(await _list_active_memory_contents(session_id))
    stored_items = []
    for item in extraction.get("items", []):
        content = item.get("content", "").strip()
        if not content or content in existing_contents:
            continue
        stored = await add_active_memory(
            session_id=session_id,
            content=content,
            metadata={
                "source": "user_implicit_llm_extracted",
                "category": item.get("category", "preference"),
                "importance": item.get("importance", "medium"),
                "raw_text": user_text,
            },
        )
        stored_items.append(stored)
        existing_contents.add(content)

    return {
        "stored": bool(stored_items),
        "reason": extraction.get("reason", ""),
        "items": stored_items,
    }


async def remove_active_memory(
    session_id: str,
    target: str,
) -> Optional[Dict[str, Any]]:
    manager = await get_memory_manager()
    return await manager.remove_active_memory(session_id, target)


async def list_active_memories(session_id: str) -> List[Dict[str, Any]]:
    manager = await get_memory_manager()
    return await manager.list_active_memories(session_id)


async def bind_profile_to_session(
    session_id: str,
    profile: Dict[str, Any],
) -> None:
    manager = await get_memory_manager()
    await manager.bind_profile_to_session(session_id, profile)


async def get_bound_profile(session_id: str) -> Optional[Dict[str, Any]]:
    manager = await get_memory_manager()
    return await manager.get_bound_profile(session_id)


async def get_long_term_profile(user_id: str) -> Dict[str, Any]:
    manager = await get_memory_manager()
    return await manager.get_long_term_profile(user_id)


async def extract_long_term_profile_update(
    user_text: str, *, llm_configs: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    prompt_messages = [
        {
            "role": "system",
            "content": (
                "你是一个结构化用户画像提取器。"
                "请从用户输入中提取稳定、跨会话有效、不会轻易漂移的用户画像信息。"
                "只提取 identity / preferences / habits / attributes / work_style。"
                "如果没有稳定信息，返回空对象。"
                "输出 JSON，例如："
                '{"identity":{"role":"小学数学老师"},"preferences":{"response_style":"简洁"},"habits":{},"attributes":{},"work_style":{}}'
            ),
        },
        {"role": "user", "content": user_text},
    ]
    try:
        async with use_llm_service(llm_configs) as llm:
            result = await llm.extract_json(prompt_messages, temperature=0.1)
    except Exception as exc:
        logger.warning("Long-term profile extraction failed: %s", exc)
        return {}
    return result if isinstance(result, dict) else {}


async def silently_update_long_term_profile(
    user_id: Optional[str],
    user_text: str,
    *,
    llm_configs: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    if not user_id:
        return {}
    updates = await extract_long_term_profile_update(user_text, llm_configs=llm_configs)
    meaningful = {k: v for k, v in updates.items() if isinstance(v, dict) and v}
    if not meaningful:
        return {}
    manager = await get_memory_manager()
    return await manager.update_long_term_profile(user_id, meaningful)


async def extract_long_term_rag_memory(
    user_text: str, assistant_text: str, *, llm_configs: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    从单轮对话中提炼可跨会话复用的高价值结论/需求/任务。
    不保存原始聊天，只保存抽象后的长期记忆片段。
    """
    prompt_messages = [
        {
            "role": "system",
            "content": (
                "你是一个跨会话长期记忆提炼器。"
                "请从这一轮对话中提炼未来可能复用的高价值信息。"
                "只保留：稳定需求、已确认偏好、明确任务目标、关键结论、重要约束。"
                "不要保留寒暄、一次性执行细节、原始逐字对话。"
                "如果没有值得跨会话保留的内容，返回空 JSON。"
                "返回 JSON，格式为："
                '{"should_store": true, "memory": "提炼后的简洁长期记忆", "category": "conclusion|requirement|task|constraint", "importance": "high|medium"}'
            ),
        },
        {
            "role": "user",
            "content": (
                f"用户消息：{user_text.strip()}\n\n"
                f"助手回复：{assistant_text.strip()}"
            ),
        },
    ]
    try:
        async with use_llm_service(llm_configs) as llm:
            result = await llm.extract_json(prompt_messages, temperature=0.1)
    except Exception as exc:
        logger.warning("Long-term RAG extraction failed: %s", exc)
        return {"should_store": False}

    if not isinstance(result, dict):
        return {"should_store": False}

    memory = str(result.get("memory", "")).strip()
    should_store = bool(result.get("should_store")) and bool(memory)
    return {
        "should_store": should_store,
        "memory": memory,
        "category": str(result.get("category", "")).strip() or "conclusion",
        "importance": str(result.get("importance", "")).strip() or "medium",
    }


async def get_messages_for_llm(
    session_id: str,
    include_summary: bool = True,
) -> List[Dict[str, str]]:
    """
    获取用于 LLM 的消息
    
    Args:
        session_id: 会话ID
        include_summary: 是否包含摘要
        
    Returns:
        消息列表
    """
    manager = await get_memory_manager()
    return await manager.get_messages_for_llm(
        session_id=session_id,
        include_summary=include_summary,
    )


async def check_and_summarize(
    session_id: str,
    summary_generator: Optional[callable] = None,
    *,
    llm_configs: Optional[Dict[str, Any]],
) -> Optional[str]:
    """
    检查是否需要摘要，如果需要则生成摘要
    
    Args:
        session_id: 会话ID
        summary_generator: 摘要生成函数 (messages) -> summary_text
        
    Returns:
        生成的摘要文本，无需摘要则返回 None
    """
    manager = await get_memory_manager()

    message_count = await manager.short_term.get_message_count(session_id)
    if message_count <= settings.MEMORY_WINDOW_SIZE:
        return None

    overflow_count = message_count - settings.MEMORY_WINDOW_SIZE
    messages_to_summarize = await manager.short_term.get_messages_for_summary(
        session_id=session_id,
        count=overflow_count,
    )
    if not messages_to_summarize:
        return None

    generator = summary_generator or partial(_generate_llm_summary, llm_configs=llm_configs)
    summary_info = await manager.summarize_messages(
        session_id=session_id,
        messages_to_summarize=messages_to_summarize,
        summary_generator=generator,
        metadata={"trigger": "manual_check"},
    )

    await manager.short_term.trim_to_size(
        session_id=session_id,
        size=settings.MEMORY_WINDOW_SIZE,
    )
    logger.info(
        "Session %s: Created summary from %s overflow messages",
        session_id,
        len(messages_to_summarize),
    )
    return summary_info["summary"] if summary_info else None


async def _generate_llm_summary(
    previous_summary: str,
    messages: List[Dict[str, Any]],
    *,
    llm_configs: Optional[Dict[str, Any]],
) -> str:
    """优先使用 LLM 生成滚动摘要：旧摘要 + 新滑出消息 => 新摘要。"""
    if not messages:
        return previous_summary or ""

    dialogue = "\n".join(
        f"{m.get('role', 'unknown')}: {m.get('content', '')}"
        for m in messages
    )
    prompt_messages = [
        {
            "role": "system",
            "content": (
                "你负责维护一份滚动更新的对话摘要。"
                "请基于“已有摘要”和“新滑出窗口的历史消息”，输出一份新的统一摘要。"
                "要求保留用户目标、关键约束、已确认结论、长期偏好、待继续事项。"
                "如果新消息与旧摘要重复，请去重合并。"
                "输出纯文本，不要使用 JSON，不要分段列出旧摘要和新消息。"
            ),
        },
        {
            "role": "user",
            "content": (
                f"已有摘要：\n{previous_summary or '（暂无）'}\n\n"
                f"新滑出窗口的历史消息：\n{dialogue[:6000]}"
            ),
        },
    ]

    try:
        async with use_llm_service(llm_configs) as llm:
            summary = await llm.chat(prompt_messages, temperature=0.2, max_tokens=300)
        summary = (summary or "").strip()
        if summary:
            return summary
    except Exception as exc:
        logger.warning("LLM summary generation failed, fallback to simple summary: %s", exc)

    latest = _generate_simple_summary(messages)
    if previous_summary:
        return f"{previous_summary}\n{latest}".strip()
    return latest


def _generate_simple_summary(messages: List[Dict[str, Any]]) -> str:
    """生成简单的摘要（不使用 LLM）"""
    user_messages = [m for m in messages if m.get("role") == "user"]
    assistant_messages = [m for m in messages if m.get("role") == "assistant"]
    
    summary_parts = []
    
    if user_messages:
        user_content = " ".join([m.get("content", "")[:50] for m in user_messages[:3]])
        summary_parts.append(f"用户询问了关于: {user_content}...")
    
    if assistant_messages:
        assistant_content = " ".join([m.get("content", "")[:50] for m in assistant_messages[:3]])
        summary_parts.append(f"助手回复了: {assistant_content}...")
    
    return " | ".join(summary_parts) if summary_parts else "对话摘要"


async def destroy_session_memory(session_id: str) -> bool:
    """
    销毁会话记忆
    
    Args:
        session_id: 会话ID
        
    Returns:
        是否销毁成功
    """
    manager = await get_memory_manager()
    return await manager.destroy_session_with_memory(session_id)


async def get_memory_stats(session_id: str) -> Dict[str, Any]:
    """
    获取记忆统计信息
    
    Args:
        session_id: 会话ID
        
    Returns:
        统计信息
    """
    manager = await get_memory_manager()
    return await manager.get_memory_stats(session_id)
