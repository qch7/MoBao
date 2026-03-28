"""
统一记忆管理器

整合会话管理、短期记忆、摘要记忆，实现会话与记忆的绑定和隔离。
"""
import inspect
from typing import Optional, List, Dict, Any, Tuple, Callable, Awaitable
import redis.asyncio as redis

from app.config import settings
from app.agents.memory.session_manager import SessionManager
from app.agents.memory.short_term_memory import ShortTermMemory
from app.agents.memory.summary_memory import SummaryMemory
from app.agents.memory.active_memory import ActiveMemory
from app.agents.memory.user_profile_memory import UserProfileMemory


class MemoryManager:
    """统一记忆管理器 - 整合会话和记忆系统"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.session_manager = SessionManager(redis_client)
        self.short_term = ShortTermMemory(redis_client)
        self.summary = SummaryMemory(redis_client)
        self.active = ActiveMemory(redis_client)
        self.user_profile = UserProfileMemory(redis_client)
        self.summary_threshold = settings.SUMMARY_THRESHOLD

    async def _refresh_memory_ttls(self, session_id: str) -> None:
        """刷新会话关联的所有 TTL，确保会话与记忆同步过期。"""
        await self.session_manager.refresh_session(session_id)
        await self.short_term.refresh_ttl(session_id)
        await self.summary.refresh_ttl(session_id)
        await self.active.refresh_ttl(session_id)

    async def touch_session(self, session_id: str) -> None:
        """对外暴露的会话续期入口。"""
        await self._refresh_memory_ttls(session_id)

    @staticmethod
    def _generate_fallback_summary(messages: List[Dict[str, Any]]) -> str:
        """在未提供 LLM 摘要器时，基于移除消息生成一个轻量摘要。"""
        if not messages:
            return ""

        user_messages = [m.get("content", "")[:80] for m in messages if m.get("role") == "user"]
        assistant_messages = [m.get("content", "")[:80] for m in messages if m.get("role") == "assistant"]
        parts: List[str] = []
        if user_messages:
            parts.append(f"老师提到：{'；'.join(user_messages[:3])}")
        if assistant_messages:
            parts.append(f"助手回应：{'；'.join(assistant_messages[:3])}")
        return " | ".join(parts) if parts else "历史对话摘要"
    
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
        await self._refresh_memory_ttls(session_id)
        return session_id
    
    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        summary_generator: Optional[Callable[..., Awaitable[str]]] = None,
    ) -> Tuple[int, Optional[Dict[str, Any]]]:
        """
        添加消息到记忆系统
        
        Args:
            session_id: 会话ID
            role: 角色
            content: 消息内容
            metadata: 元数据
            
        Returns:
            (当前消息数量, 本次生成的摘要信息)
        """
        count, removed_messages = await self.short_term.add_message(
            session_id=session_id,
            role=role,
            content=content,
            metadata=metadata,
        )
        await self._refresh_memory_ttls(session_id)

        summary_record: Optional[Dict[str, Any]] = None
        if removed_messages:
            summary_record = await self.summarize_messages(
                session_id=session_id,
                messages_to_summarize=removed_messages,
                summary_generator=summary_generator,
                metadata={"trigger": "window_overflow"},
            )
            await self._refresh_memory_ttls(session_id)

        return count, summary_record
    
    async def get_context(
        self,
        session_id: str,
        include_summary: bool = True,
        message_limit: Optional[int] = None,
        user_id: Optional[str] = None,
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
        await self._refresh_memory_ttls(session_id)
        
        messages = await self.short_term.get_messages(
            session_id=session_id,
            limit=message_limit,
        )
        
        context = {
            "session_id": session_id,
            "messages": messages,
            "message_count": len(messages),
        }

        context["active_memories"] = await self.active.list_memories(session_id)
        context["bound_profile"] = await self.active.get_bound_profile(session_id)
        context["long_term_profile"] = await self.user_profile.get_profile(user_id) if user_id else {}
        
        if include_summary:
            summaries = await self.summary.get_summaries(session_id)
            context["summaries"] = summaries
            context["combined_summary"] = await self.summary.get_combined_summary(session_id)
        
        return context
    
    async def get_messages_for_llm(
        self,
        session_id: str,
        include_summary: bool = True,
        user_id: Optional[str] = None,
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
            user_id=user_id,
        )
        
        messages = []
        
        if include_summary and context.get("combined_summary"):
            messages.append({
                "role": "system",
                "content": f"以下是之前对话的摘要，供你参考：\n{context['combined_summary']}",
            })

        active_memories = context.get("active_memories", [])
        if active_memories:
            memory_lines = "\n".join(
                f"- {item.get('content', '')}"
                for item in active_memories
            )
            messages.append({
                "role": "system",
                "content": f"以下是用户明确要求记住的信息：\n{memory_lines}",
            })

        bound_profile = context.get("bound_profile")
        if bound_profile:
            messages.append({
                "role": "system",
                "content": (
                    "当前会话绑定的教师身份卡："
                    f"{bound_profile.get('name', '')} / {bound_profile.get('grade', '')} / "
                    f"{bound_profile.get('subject', '')}"
                ),
            })

        long_term_profile = context.get("long_term_profile") or {}
        if long_term_profile:
            messages.append({
                "role": "system",
                "content": f"以下是跨会话稳定用户画像：\n{long_term_profile}",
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
        metadata: Optional[Dict[str, Any]] = None,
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
        
        existing_summary = await self.summary.get_combined_summary(session_id)
        existing_items = await self.summary.get_summaries(session_id)
        previous_message_count = sum(item.get("message_count", 0) for item in existing_items)
        combined_time_range = dict(time_range)
        if existing_items:
            previous_range = existing_items[0].get("time_range", {}) or {}
            combined_time_range["start"] = previous_range.get("start", combined_time_range.get("start", ""))

        await self.summary.replace_summary(
            session_id=session_id,
            summary=summary_text,
            message_count=previous_message_count + len(messages_to_summarize),
            time_range=combined_time_range,
            metadata={
                **(metadata or {}),
                "summary_mode": "rolling",
                "had_previous_summary": bool(existing_summary),
            },
        )
        await self._refresh_memory_ttls(session_id)
        return True

    async def summarize_messages(
        self,
        session_id: str,
        messages_to_summarize: List[Dict[str, Any]],
        summary_generator: Optional[Callable[..., Awaitable[str]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """将一批消息压缩为长期摘要。"""
        if not messages_to_summarize:
            return None

        previous_summary = await self.summary.get_combined_summary(session_id)
        if summary_generator:
            try:
                params = inspect.signature(summary_generator).parameters
                if len(params) >= 2:
                    summary_text = await summary_generator(previous_summary, messages_to_summarize)
                else:
                    summary_text = await summary_generator(messages_to_summarize)
            except (TypeError, ValueError):
                summary_text = await summary_generator(messages_to_summarize)
        else:
            if previous_summary:
                latest = self._generate_fallback_summary(messages_to_summarize)
                summary_text = f"{previous_summary}\n{latest}".strip()
            else:
                summary_text = self._generate_fallback_summary(messages_to_summarize)

        await self.create_summary_from_old_messages(
            session_id=session_id,
            summary_text=summary_text,
            messages_to_summarize=messages_to_summarize,
            metadata=metadata,
        )

        return {
            "summary": summary_text,
            "message_count": len(messages_to_summarize),
            "previous_summary": previous_summary,
            "metadata": metadata or {},
        }
    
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
        await self.active.clear(session_id)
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
        active_memory_count = len(await self.active.list_memories(session_id))
        bound_profile = await self.active.get_bound_profile(session_id)
        
        return {
            "session_id": session_id,
            "session_exists": session is not None,
            "message_count": message_count,
            "summary_count": summary_count,
            "active_memory_count": active_memory_count,
            "bound_profile": bound_profile,
            "window_size": settings.MEMORY_WINDOW_SIZE,
            "summary_threshold": self.summary_threshold,
        }

    async def add_active_memory(
        self,
        session_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        item = await self.active.add_memory(session_id, content, metadata=metadata)
        await self._refresh_memory_ttls(session_id)
        return item

    async def remove_active_memory(self, session_id: str, target: str) -> Optional[Dict[str, Any]]:
        removed = await self.active.remove_memory(session_id, target)
        await self._refresh_memory_ttls(session_id)
        return removed

    async def list_active_memories(self, session_id: str) -> List[Dict[str, Any]]:
        await self._refresh_memory_ttls(session_id)
        return await self.active.list_memories(session_id)

    async def bind_profile_to_session(
        self,
        session_id: str,
        profile: Dict[str, Any],
    ) -> None:
        await self.active.bind_profile(session_id, profile)
        await self._refresh_memory_ttls(session_id)

    async def get_bound_profile(self, session_id: str) -> Optional[Dict[str, Any]]:
        await self._refresh_memory_ttls(session_id)
        return await self.active.get_bound_profile(session_id)

    async def get_long_term_profile(self, user_id: str) -> Dict[str, Any]:
        await self.user_profile.refresh_ttl(user_id)
        return await self.user_profile.get_profile(user_id)

    async def update_long_term_profile(self, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        return await self.user_profile.upsert_profile(user_id, updates)
