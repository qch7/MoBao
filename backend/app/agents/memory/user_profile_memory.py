"""
用户画像记忆管理器

存储跨会话、结构化、稳定的用户画像。
"""
import json
from typing import Any, Dict, Optional

import redis.asyncio as redis

from app.config import settings


class UserProfileMemory:
    KEY_PREFIX = "memory:user_profile"

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.expire_seconds = settings.SESSION_EXPIRE_SECONDS * 4

    def _profile_key(self, user_id: str) -> str:
        return f"{self.KEY_PREFIX}:{user_id}"

    async def get_profile(self, user_id: str) -> Dict[str, Any]:
        raw = await self.redis.get(self._profile_key(user_id))
        return json.loads(raw) if raw else {}

    async def upsert_profile(self, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        current = await self.get_profile(user_id)
        merged = {
            "identity": {**(current.get("identity") or {}), **(updates.get("identity") or {})},
            "preferences": {**(current.get("preferences") or {}), **(updates.get("preferences") or {})},
            "habits": {**(current.get("habits") or {}), **(updates.get("habits") or {})},
            "attributes": {**(current.get("attributes") or {}), **(updates.get("attributes") or {})},
            "work_style": {**(current.get("work_style") or {}), **(updates.get("work_style") or {})},
        }
        await self.redis.set(self._profile_key(user_id), json.dumps(merged, ensure_ascii=False), ex=self.expire_seconds)
        return merged

    async def clear(self, user_id: str) -> bool:
        deleted = await self.redis.delete(self._profile_key(user_id))
        return deleted > 0

    async def refresh_ttl(self, user_id: str) -> bool:
        key = self._profile_key(user_id)
        exists = await self.redis.exists(key)
        if exists:
            await self.redis.expire(key, self.expire_seconds)
            return True
        return False
