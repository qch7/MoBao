"""
主动记忆管理器

存储用户显式要求“记住”的内容，以及当前会话绑定的身份卡信息。
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import redis.asyncio as redis

from app.config import settings


class ActiveMemory:
    """会话级主动记忆与身份卡绑定。"""

    MEMORY_KEY_PREFIX = "memory:active"
    PROFILE_KEY_PREFIX = "memory:profile"

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.expire_seconds = settings.SESSION_EXPIRE_SECONDS

    def _memory_key(self, session_id: str) -> str:
        return f"{self.MEMORY_KEY_PREFIX}:{session_id}"

    def _profile_key(self, session_id: str) -> str:
        return f"{self.PROFILE_KEY_PREFIX}:{session_id}"

    async def add_memory(
        self,
        session_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        item = {
            "id": str(uuid.uuid4()),
            "content": content.strip(),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        }
        key = self._memory_key(session_id)
        await self.redis.rpush(key, json.dumps(item, ensure_ascii=False))
        await self.redis.expire(key, self.expire_seconds)
        return item

    async def list_memories(self, session_id: str) -> List[Dict[str, Any]]:
        key = self._memory_key(session_id)
        rows = await self.redis.lrange(key, 0, -1)
        return [json.loads(row) for row in rows]

    async def remove_memory(self, session_id: str, target: str) -> Optional[Dict[str, Any]]:
        key = self._memory_key(session_id)
        memories = await self.list_memories(session_id)
        lowered = target.strip().lower()
        remaining: List[Dict[str, Any]] = []
        removed: Optional[Dict[str, Any]] = None

        for item in memories:
            content = str(item.get("content", ""))
            if removed is None and (
                item.get("id") == target
                or content.strip() == target.strip()
                or lowered in content.lower()
            ):
                removed = item
                continue
            remaining.append(item)

        if removed is None:
            return None

        pipe = self.redis.pipeline()
        pipe.delete(key)
        if remaining:
            pipe.rpush(key, *[json.dumps(item, ensure_ascii=False) for item in remaining])
            pipe.expire(key, self.expire_seconds)
        await pipe.execute()
        return removed

    async def clear(self, session_id: str) -> bool:
        deleted = await self.redis.delete(self._memory_key(session_id), self._profile_key(session_id))
        return deleted > 0

    async def bind_profile(
        self,
        session_id: str,
        profile: Dict[str, Any],
    ) -> None:
        await self.redis.set(
            self._profile_key(session_id),
            json.dumps(profile, ensure_ascii=False),
            ex=self.expire_seconds,
        )

    async def get_bound_profile(self, session_id: str) -> Optional[Dict[str, Any]]:
        raw = await self.redis.get(self._profile_key(session_id))
        return json.loads(raw) if raw else None

    async def refresh_ttl(self, session_id: str) -> bool:
        exists = False
        for key in (self._memory_key(session_id), self._profile_key(session_id)):
            if await self.redis.exists(key):
                await self.redis.expire(key, self.expire_seconds)
                exists = True
        return exists
