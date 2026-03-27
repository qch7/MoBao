"""
Redis 记忆后端

实现 MemoryBackend 接口，与现有系统集成。
"""
from typing import Any, Dict, Optional
import redis.asyncio as redis

from app.agents.memory.base import MemoryBackend
from app.agents.memory.memory_manager import MemoryManager


class RedisMemoryBackend(MemoryBackend):
    """Redis 记忆后端 - 实现 MemoryBackend 接口"""
    
    def __init__(self, redis_client: redis.Redis):
        self.memory_manager = MemoryManager(redis_client)
    
    async def load(self, session_id: str) -> Dict[str, Any]:
        """
        加载指定会话的记忆上下文
        
        Args:
            session_id: 会话ID
            
        Returns:
            记忆上下文字典
        """
        context = await self.memory_manager.get_context(
            session_id=session_id,
            include_summary=True,
        )
        
        return {
            "memory_context": {
                "messages": context.get("messages", []),
                "summaries": context.get("summaries", []),
                "combined_summary": context.get("combined_summary", ""),
                "message_count": context.get("message_count", 0),
                "active_memories": context.get("active_memories", []),
                "bound_profile": context.get("bound_profile"),
            }
        }
    
    async def save(self, session_id: str, state: Dict[str, Any]) -> None:
        """
        将当前轮次的关键信息持久化
        
        Args:
            session_id: 会话ID
            state: 状态字典
        """
        messages = state.get("messages", [])
        
        if messages:
            last_message = messages[-1]
            role = getattr(last_message, "type", "unknown")
            content = getattr(last_message, "content", "")
            
            if role == "human":
                role = "user"
            elif role == "ai":
                role = "assistant"
            
            await self.memory_manager.add_message(
                session_id=session_id,
                role=role,
                content=str(content),
            )
    
    async def clear(self, session_id: str) -> None:
        """
        清除指定会话的记忆
        
        Args:
            session_id: 会话ID
        """
        await self.memory_manager.destroy_session_with_memory(session_id)
    
    async def create_session(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        创建新会话
        
        Args:
            user_id: 用户ID
            session_id: 可选的会话ID
            metadata: 元数据
            
        Returns:
            会话ID
        """
        return await self.memory_manager.create_session_with_memory(
            user_id=user_id,
            session_id=session_id,
            metadata=metadata,
        )
    
    async def get_messages_for_llm(
        self,
        session_id: str,
        include_summary: bool = True,
    ) -> list:
        """
        获取用于 LLM 的消息
        
        Args:
            session_id: 会话ID
            include_summary: 是否包含摘要
            
        Returns:
            消息列表
        """
        return await self.memory_manager.get_messages_for_llm(
            session_id=session_id,
            include_summary=include_summary,
        )
