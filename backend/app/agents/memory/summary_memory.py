"""
摘要记忆管理器

将淘汰的短期记忆转为摘要，长期保存。
"""
import json
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
import redis.asyncio as redis

from app.config import settings


class SummaryMemory:
    """摘要记忆 - 长期保存的对话摘要"""
    
    KEY_PREFIX = "memory:summary"
    COMBINED_KEY_PREFIX = "memory:summary:combined"
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.expire_seconds = settings.SESSION_EXPIRE_SECONDS
    
    def _summary_key(self, session_id: str) -> str:
        """生成摘要记忆键"""
        return f"{self.KEY_PREFIX}:{session_id}"

    def _combined_summary_key(self, session_id: str) -> str:
        """生成合并摘要键。"""
        return f"{self.COMBINED_KEY_PREFIX}:{session_id}"
    
    async def add_summary(
        self,
        session_id: str,
        summary: str,
        message_count: int,
        time_range: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        添加摘要
        
        Args:
            session_id: 会话ID
            summary: 摘要内容
            message_count: 摘要涵盖的消息数量
            time_range: 时间范围 {start: iso, end: iso}
            metadata: 额外元数据
            
        Returns:
            当前摘要数量
        """
        key = self._summary_key(session_id)
        combined_key = self._combined_summary_key(session_id)
        
        summary_item = {
            "summary": summary,
            "message_count": message_count,
            "time_range": time_range or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        }
        
        await self.redis.rpush(key, json.dumps(summary_item))
        await self.redis.expire(key, self.expire_seconds)

        existing_combined = await self.redis.get(combined_key)
        if existing_combined:
            combined_summary = f"{existing_combined}\n[摘要{await self.redis.llen(key)}] {summary}"
        else:
            combined_summary = f"[摘要1] {summary}"
        await self.redis.set(combined_key, combined_summary, ex=self.expire_seconds)
        
        return await self.redis.llen(key)

    async def replace_summary(
        self,
        session_id: str,
        summary: str,
        message_count: int,
        time_range: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        用新的统一摘要覆盖该会话已有摘要。
        """
        key = self._summary_key(session_id)
        combined_key = self._combined_summary_key(session_id)
        summary_item = {
            "summary": summary,
            "message_count": message_count,
            "time_range": time_range or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        }
        await self.redis.delete(key, combined_key)
        await self.redis.rpush(key, json.dumps(summary_item))
        await self.redis.expire(key, self.expire_seconds)
        await self.redis.set(combined_key, summary, ex=self.expire_seconds)
        return 1
    
    async def get_summaries(
        self,
        session_id: str,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取所有摘要
        
        Args:
            session_id: 会话ID
            limit: 限制返回数量
            
        Returns:
            摘要列表（按时间正序）
        """
        key = self._summary_key(session_id)
        
        if limit is None:
            summaries = await self.redis.lrange(key, 0, -1)
        else:
            summaries = await self.redis.lrange(key, 0, limit - 1)
        
        result = []
        for summary_json in summaries:
            result.append(json.loads(summary_json))
        
        return result
    
    async def get_latest_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取最新的摘要
        
        Args:
            session_id: 会话ID
            
        Returns:
            最新摘要，不存在则返回 None
        """
        key = self._summary_key(session_id)
        summaries = await self.redis.lrange(key, -1, -1)
        
        if not summaries:
            return None
        
        return json.loads(summaries[0])
    
    async def get_combined_summary(self, session_id: str) -> str:
        """
        获取合并后的摘要文本
        
        Args:
            session_id: 会话ID
            
        Returns:
            合并后的摘要文本
        """
        combined_key = self._combined_summary_key(session_id)
        combined = await self.redis.get(combined_key)
        if combined:
            return combined

        summaries = await self.get_summaries(session_id)
        if not summaries:
            return ""

        parts = [f"[摘要{i}] {s['summary']}" for i, s in enumerate(summaries, 1)]
        combined = "\n".join(parts)
        await self.redis.set(combined_key, combined, ex=self.expire_seconds)
        return combined
    
    async def get_summary_count(self, session_id: str) -> int:
        """
        获取摘要数量
        
        Args:
            session_id: 会话ID
            
        Returns:
            摘要数量
        """
        key = self._summary_key(session_id)
        return await self.redis.llen(key)
    
    async def clear(self, session_id: str) -> bool:
        """
        清空摘要记忆
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否清空成功
        """
        key = self._summary_key(session_id)
        combined_key = self._combined_summary_key(session_id)
        deleted = await self.redis.delete(key, combined_key)
        return deleted > 0

    async def refresh_ttl(self, session_id: str) -> bool:
        """刷新摘要相关 TTL。"""
        key = self._summary_key(session_id)
        combined_key = self._combined_summary_key(session_id)
        exists = False
        if await self.redis.exists(key):
            await self.redis.expire(key, self.expire_seconds)
            exists = True
        if await self.redis.exists(combined_key):
            await self.redis.expire(combined_key, self.expire_seconds)
            exists = True
        return exists
    
    async def merge_summaries(
        self,
        session_id: str,
        max_count: int = 5,
    ) -> Optional[str]:
        """
        合并多个摘要为一个（当摘要过多时）
        
        Args:
            session_id: 会话ID
            max_count: 最大摘要数量，超过则合并
            
        Returns:
            合并后的摘要文本，无需合并则返回 None
        """
        count = await self.get_summary_count(session_id)
        
        if count <= max_count:
            return None
        
        summaries = await self.get_summaries(session_id)
        
        combined_text = await self.get_combined_summary(session_id)
        
        total_messages = sum(s.get("message_count", 0) for s in summaries)
        
        time_range = {}
        if summaries:
            first = summaries[0].get("time_range", {})
            last = summaries[-1].get("time_range", {})
            time_range = {
                "start": first.get("start", ""),
                "end": last.get("end", ""),
            }
        
        await self.clear(session_id)
        
        await self.add_summary(
            session_id,
            f"历史对话摘要：{combined_text}",
            total_messages,
            time_range,
            {"merged": True, "original_count": count},
        )
        
        return combined_text
