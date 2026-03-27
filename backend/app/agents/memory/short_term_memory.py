"""
短期记忆管理器

使用滑动窗口保存最近的原始对话，自动清理旧数据。
"""
import json
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple
import redis.asyncio as redis

from app.config import settings


class ShortTermMemory:
    """短期记忆 - 基于滑动窗口的对话存储"""
    
    KEY_PREFIX = "memory:short"
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.window_size = settings.MEMORY_WINDOW_SIZE
        self.expire_seconds = settings.SESSION_EXPIRE_SECONDS
    
    def _memory_key(self, session_id: str) -> str:
        """生成短期记忆键"""
        return f"{self.KEY_PREFIX}:{session_id}"
    
    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """
        添加消息到短期记忆
        
        Args:
            session_id: 会话ID
            role: 角色 (user/assistant/system)
            content: 消息内容
            metadata: 额外元数据
            
        Returns:
            (当前窗口内的消息数量, 因窗口裁剪移除的消息列表)
        """
        key = self._memory_key(session_id)
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        }
        
        await self.redis.lpush(key, json.dumps(message))
        
        count = await self.redis.llen(key)
        removed_messages: List[Dict[str, Any]] = []
        while count > self.window_size:
            removed = await self.redis.rpop(key)
            if not removed:
                break
            removed_messages.append(json.loads(removed))
            count -= 1

        await self.redis.expire(key, self.expire_seconds)

        return count, removed_messages
    
    async def get_messages(
        self,
        session_id: str,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取短期记忆中的消息
        
        Args:
            session_id: 会话ID
            limit: 限制返回数量，None 表示返回全部
            
        Returns:
            消息列表（按时间正序）
        """
        key = self._memory_key(session_id)
        
        if limit is None:
            limit = self.window_size
        
        messages = await self.redis.lrange(key, 0, limit - 1)
        
        result = []
        for msg_json in messages:
            msg = json.loads(msg_json)
            result.append(msg)
        
        result.reverse()
        
        return result
    
    async def get_message_count(self, session_id: str) -> int:
        """
        获取消息数量
        
        Args:
            session_id: 会话ID
            
        Returns:
            消息数量
        """
        key = self._memory_key(session_id)
        return await self.redis.llen(key)
    
    async def clear(self, session_id: str) -> bool:
        """
        清空短期记忆
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否清空成功
        """
        key = self._memory_key(session_id)
        deleted = await self.redis.delete(key)
        return deleted > 0

    async def refresh_ttl(self, session_id: str) -> bool:
        """刷新短期记忆 TTL。"""
        key = self._memory_key(session_id)
        exists = await self.redis.exists(key)
        if not exists:
            return False
        await self.redis.expire(key, self.expire_seconds)
        return True
    
    async def get_last_message(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取最后一条消息
        
        Args:
            session_id: 会话ID
            
        Returns:
            最后一条消息，不存在则返回 None
        """
        key = self._memory_key(session_id)
        messages = await self.redis.lrange(key, 0, 0)
        
        if not messages:
            return None
        
        return json.loads(messages[0])
    
    async def get_messages_for_summary(self, session_id: str, count: int) -> List[Dict[str, Any]]:
        """
        获取需要摘要的旧消息（从窗口末尾获取）
        
        Args:
            session_id: 会话ID
            count: 需要获取的消息数量
            
        Returns:
            旧消息列表（按时间正序）
        """
        key = self._memory_key(session_id)
        total = await self.redis.llen(key)
        
        if total <= self.window_size - settings.SUMMARY_THRESHOLD:
            return []
        
        start = total - count
        if start < 0:
            start = 0
        
        messages = await self.redis.lrange(key, start, total - 1)
        
        result = []
        for msg_json in messages:
            msg = json.loads(msg_json)
            result.append(msg)
        
        result.reverse()
        
        return result
    
    async def trim_to_size(self, session_id: str, size: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        裁剪记忆到指定大小，返回被移除的消息
        
        Args:
            session_id: 会话ID
            size: 目标大小，None 表示使用默认窗口大小
            
        Returns:
            被移除的消息列表
        """
        if size is None:
            size = self.window_size
        
        key = self._memory_key(session_id)
        current_size = await self.redis.llen(key)
        
        if current_size <= size:
            return []
        
        removed_count = current_size - size
        removed_messages = []
        
        for _ in range(removed_count):
            removed = await self.redis.rpop(key)
            if removed:
                removed_messages.append(json.loads(removed))
        
        return removed_messages
