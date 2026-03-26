"""
统一记忆管理器

整合会话管理、短期记忆、摘要记忆，实现会话与记忆的绑定和隔离。
"""
import json
from typing import Optional, List, Dict, Any, Tuple
import redis.asyncio as redis

from app.config import settings
from app.agents.memory.session_manager import SessionManager
from app.agents.memory.short_term_memory import ShortTermMemory
from app.agents.memory.summary_memory import SummaryMemory


class MemoryManager:
    """统一记忆管理器 - 整合会话和记忆系统"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.session_manager = SessionManager(redis_client)
        self.short_term = ShortTermMemory(redis_client)
        self.summary = SummaryMemory(redis_client)
        self.summary_threshold = settings.SUMMARY_THRESHOLD
    
    async def create_session_with_memory(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        创建会话并初始化记忆
        
        Args:
            user_id: 用户ID
            session_id: 可选的会话ID
            metadata: 会话元数据
            
        Returns:
            会话ID
        """
        session_id = await self.session_manager.create_session(
            user_id=user_id,
            session_id=session_id,
            metadata=metadata,
        )
        
        return session_id
    
    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, Optional[Dict[str, Any]]]:
        """
        添加消息到记忆系统
        
        Args:
            session_id: 会话ID
            role: 角色
            content: 消息内容
            metadata: 元数据
            
        Returns:
            (当前消息数量, 被移除的消息)
        """
        await self.session_manager.refresh_session(session_id)
        
        count, removed_msg = await self.short_term.add_message(
            session_id=session_id,
            role=role,
            content=content,
            metadata=metadata,
        )
        
        return count, removed_msg
    
    async def get_context(
        self,
        session_id: str,
        include_summary: bool = True,
        message_limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        获取完整的记忆上下文
        
        Args:
            session_id: 会话ID
            include_summary: 是否包含摘要
            message_limit: 消息限制
            
        Returns:
            记忆上下文字典
        """
        await self.session_manager.refresh_session(session_id)
        
        messages = await self.short_term.get_messages(
            session_id=session_id,
            limit=message_limit,
        )
        
        context = {
            "session_id": session_id,
            "messages": messages,
            "message_count": len(messages),
        }
        
        if include_summary:
            summaries = await self.summary.get_summaries(session_id)
            context["summaries"] = summaries
            context["combined_summary"] = await self.summary.get_combined_summary(session_id)
        
        return context
    
    async def get_messages_for_llm(
        self,
        session_id: str,
        include_summary: bool = True,
    ) -> List[Dict[str, str]]:
        """
        获取用于 LLM 的消息格式
        
        Args:
            session_id: 会话ID
            include_summary: 是否包含摘要作为系统消息
            
        Returns:
            LLM 格式的消息列表
        """
        context = await self.get_context(
            session_id=session_id,
            include_summary=include_summary,
        )
        
        messages = []
        
        if include_summary and context.get("combined_summary"):
            messages.append({
                "role": "system",
                "content": f"以下是之前对话的摘要，供你参考：\n{context['combined_summary']}",
            })
        
        for msg in context.get("messages", []):
            messages.append({
                "role": msg["role"],
                "content": msg["content"],
            })
        
        return messages
    
    async def should_summarize(self, session_id: str) -> bool:
        """
        检查是否需要进行摘要
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否需要摘要
        """
        count = await self.short_term.get_message_count(session_id)
        return count >= self.summary_threshold
    
    async def create_summary_from_old_messages(
        self,
        session_id: str,
        summary_text: str,
        messages_to_summarize: List[Dict[str, Any]],
    ) -> bool:
        """
        从旧消息创建摘要
        
        Args:
            session_id: 会话ID
            summary_text: 摘要文本
            messages_to_summarize: 要摘要的消息列表
            
        Returns:
            是否创建成功
        """
        if not messages_to_summarize:
            return False
        
        time_range = {}
        if messages_to_summarize:
            first = messages_to_summarize[0]
            last = messages_to_summarize[-1]
            time_range = {
                "start": first.get("timestamp", ""),
                "end": last.get("timestamp", ""),
            }
        
        await self.summary.add_summary(
            session_id=session_id,
            summary=summary_text,
            message_count=len(messages_to_summarize),
            time_range=time_range,
        )
        
        return True
    
    async def destroy_session_with_memory(self, session_id: str) -> bool:
        """
        销毁会话及其所有记忆
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否销毁成功
        """
        await self.short_term.clear(session_id)
        await self.summary.clear(session_id)
        result = await self.session_manager.destroy_session(session_id)
        
        return result
    
    async def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话信息
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话信息
        """
        return await self.session_manager.get_session(session_id)
    
    async def is_session_valid(self, session_id: str, user_id: Optional[str] = None) -> bool:
        """
        检查会话是否有效
        
        Args:
            session_id: 会话ID
            user_id: 用户ID
            
        Returns:
            是否有效
        """
        return await self.session_manager.is_session_valid(session_id, user_id)
    
    async def list_user_sessions(self, user_id: str) -> List[str]:
        """
        获取用户的所有会话
        
        Args:
            user_id: 用户ID
            
        Returns:
            会话ID列表
        """
        return await self.session_manager.list_user_sessions(user_id)
    
    async def update_session_metadata(
        self,
        session_id: str,
        metadata: Dict[str, Any],
    ) -> bool:
        """
        更新会话元数据
        
        Args:
            session_id: 会话ID
            metadata: 元数据
            
        Returns:
            是否更新成功
        """
        return await self.session_manager.update_session_metadata(session_id, metadata)
    
    async def get_memory_stats(self, session_id: str) -> Dict[str, Any]:
        """
        获取记忆统计信息
        
        Args:
            session_id: 会话ID
            
        Returns:
            统计信息
        """
        session = await self.session_manager.get_session(session_id)
        message_count = await self.short_term.get_message_count(session_id)
        summary_count = await self.summary.get_summary_count(session_id)
        
        return {
            "session_id": session_id,
            "session_exists": session is not None,
            "message_count": message_count,
            "summary_count": summary_count,
            "window_size": settings.MEMORY_WINDOW_SIZE,
            "summary_threshold": self.summary_threshold,
        }
