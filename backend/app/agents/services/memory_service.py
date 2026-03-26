"""
记忆系统集成服务

将 Redis 记忆系统集成到现有的对话流程中。
"""
import logging
from typing import Optional, List, Dict, Any
import redis.asyncio as redis

from app.services.redis_service import get_redis
from app.agents.memory import MemoryManager, RedisMemoryBackend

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
        await manager.session_manager.refresh_session(session_id)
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
    count, _ = await manager.add_message(
        session_id=session_id,
        role=role,
        content=content,
        metadata=metadata,
    )
    return count


async def get_memory_context(
    session_id: str,
    include_summary: bool = True,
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
    )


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
    
    should_summarize = await manager.should_summarize(session_id)
    if not should_summarize:
        return None
    
    messages_to_summarize = await manager.short_term.get_messages_for_summary(
        session_id=session_id,
        count=settings.SUMMARY_THRESHOLD // 2,
    )
    
    if not messages_to_summarize:
        return None
    
    if summary_generator:
        summary_text = await summary_generator(messages_to_summarize)
    else:
        summary_text = _generate_simple_summary(messages_to_summarize)
    
    await manager.create_summary_from_old_messages(
        session_id=session_id,
        summary_text=summary_text,
        messages_to_summarize=messages_to_summarize,
    )
    
    removed = await manager.short_term.trim_to_size(
        session_id=session_id,
        size=settings.MEMORY_WINDOW_SIZE - settings.SUMMARY_THRESHOLD // 2,
    )
    
    logger.info(f"Session {session_id}: Created summary from {len(messages_to_summarize)} messages")
    
    return summary_text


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


from app.config import settings
