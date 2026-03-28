"""
Redis 会话管理器

负责会话的创建、刷新、销毁、超时管理和多会话隔离。
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import redis.asyncio as redis

from app.config import settings


class SessionManager:
    """会话管理器 - 基于 Redis 实现"""
    
    KEY_PREFIX = "session"
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.expire_seconds = settings.SESSION_EXPIRE_SECONDS
    
    def _session_key(self, session_id: str) -> str:
        """生成会话键"""
        return f"{self.KEY_PREFIX}:{session_id}"
    
    def _user_sessions_key(self, user_id: str) -> str:
        """生成用户会话列表键"""
        return f"{self.KEY_PREFIX}:user:{user_id}"
    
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
            session_id: 可选的会话ID，不提供则自动生成
            metadata: 会话元数据
            
        Returns:
            会话ID
        """
        if session_id is None:
            session_id = str(uuid.uuid4())
        
        now = datetime.now(timezone.utc).isoformat()
        
        session_data = {
            "id": session_id,
            "user_id": user_id,
            "created_at": now,
            "updated_at": now,
            "metadata": metadata or {},
            "status": "active",
        }
        
        key = self._session_key(session_id)
        
        await self.redis.hset(key, mapping={
            "id": session_id,
            "user_id": user_id,
            "created_at": now,
            "updated_at": now,
            "metadata": json.dumps(metadata or {}),
            "status": "active",
        })
        
        await self.redis.expire(key, self.expire_seconds)
        
        user_sessions_key = self._user_sessions_key(user_id)
        await self.redis.sadd(user_sessions_key, session_id)
        await self.redis.expire(user_sessions_key, self.expire_seconds)
        
        return session_id
    
    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话信息
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话数据字典，不存在则返回 None
        """
        key = self._session_key(session_id)
        data = await self.redis.hgetall(key)
        
        if not data:
            return None
        
        return {
            "id": data["id"],
            "user_id": data["user_id"],
            "created_at": data["created_at"],
            "updated_at": data["updated_at"],
            "metadata": json.loads(data.get("metadata", "{}")),
            "status": data.get("status", "active"),
        }
    
    async def refresh_session(self, session_id: str) -> bool:
        """
        刷新会话过期时间
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否刷新成功
        """
        key = self._session_key(session_id)
        
        exists = await self.redis.exists(key)
        if not exists:
            return False
        
        now = datetime.now(timezone.utc).isoformat()
        await self.redis.hset(key, "updated_at", now)
        await self.redis.expire(key, self.expire_seconds)
        
        data = await self.redis.hget(key, "user_id")
        if data:
            user_sessions_key = self._user_sessions_key(data)
            await self.redis.expire(user_sessions_key, self.expire_seconds)
        
        return True
    
    async def update_session_metadata(
        self,
        session_id: str,
        metadata: Dict[str, Any],
    ) -> bool:
        """
        更新会话元数据
        
        Args:
            session_id: 会话ID
            metadata: 新的元数据（会合并到现有元数据）
            
        Returns:
            是否更新成功
        """
        key = self._session_key(session_id)
        
        exists = await self.redis.exists(key)
        if not exists:
            return False
        
        current_metadata = await self.redis.hget(key, "metadata")
        current = json.loads(current_metadata) if current_metadata else {}
        current.update(metadata)
        
        now = datetime.now(timezone.utc).isoformat()
        await self.redis.hset(key, mapping={
            "metadata": json.dumps(current),
            "updated_at": now,
        })
        
        return True
    
    async def destroy_session(self, session_id: str) -> bool:
        """
        销毁会话
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否销毁成功
        """
        key = self._session_key(session_id)
        
        user_id = await self.redis.hget(key, "user_id")
        
        deleted = await self.redis.delete(key)
        
        if user_id:
            user_sessions_key = self._user_sessions_key(user_id)
            await self.redis.srem(user_sessions_key, session_id)
        
        return deleted > 0
    
    async def list_user_sessions(self, user_id: str) -> List[str]:
        """
        获取用户的所有会话ID列表
        
        Args:
            user_id: 用户ID
            
        Returns:
            会话ID列表
        """
        user_sessions_key = self._user_sessions_key(user_id)
        sessions = await self.redis.smembers(user_sessions_key)
        
        valid_sessions = []
        for session_id in sessions:
            key = self._session_key(session_id)
            if await self.redis.exists(key):
                valid_sessions.append(session_id)
            else:
                await self.redis.srem(user_sessions_key, session_id)
        
        return valid_sessions
    
    async def is_session_valid(self, session_id: str, user_id: Optional[str] = None) -> bool:
        """
        检查会话是否有效
        
        Args:
            session_id: 会话ID
            user_id: 可选的用户ID，用于验证会话归属
            
        Returns:
            会话是否有效
        """
        key = self._session_key(session_id)
        exists = await self.redis.exists(key)
        
        if not exists:
            return False
        
        if user_id:
            session_user_id = await self.redis.hget(key, "user_id")
            return session_user_id == user_id
        
        return True
    
    async def get_session_count(self, user_id: str) -> int:
        """
        获取用户的活跃会话数量
        
        Args:
            user_id: 用户ID
            
        Returns:
            会话数量
        """
        sessions = await self.list_user_sessions(user_id)
        return len(sessions)
