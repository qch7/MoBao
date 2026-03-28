"""Redis 连接管理器"""
import redis.asyncio as redis
from typing import Optional
from app.config import settings


class RedisManager:
    """Redis 连接管理器（单例模式）"""
    
    _instance: Optional["RedisManager"] = None
    _client: Optional[redis.Redis] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    async def connect(self) -> redis.Redis:
        """建立 Redis 连接"""
        if self._client is None:
            self._client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD,
                db=settings.REDIS_DB,
                decode_responses=True,
                encoding="utf-8",
            )
        return self._client
    
    async def disconnect(self):
        """关闭 Redis 连接"""
        if self._client:
            await self._client.close()
            self._client = None
    
    @property
    def client(self) -> redis.Redis:
        """获取 Redis 客户端"""
        if self._client is None:
            raise RuntimeError("Redis not connected. Call connect() first.")
        return self._client


redis_manager = RedisManager()


async def get_redis() -> redis.Redis:
    """获取 Redis 连接（依赖注入）"""
    return await redis_manager.connect()
