"""数据库引擎与会话管理"""
import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """ORM 基类"""
    pass


# 异步引擎
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_size=5,
    max_overflow=10,
)

# 异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db():
    """FastAPI 依赖注入：提供数据库会话"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db():
    """启动时创建 pgvector 扩展和所有表"""
    import app.entity.db  # noqa: F401 — 确保模型已加载

    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('mobao-schema:' || current_schema(), 0))"))
            # 启用 pgvector 扩展
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            # 创建所有表
            await conn.run_sync(Base.metadata.create_all)
            from app.services.schema_migrations import apply_migrations
            await apply_migrations(conn)
            from app.services.secret_box import encrypt_legacy_api_keys
            await encrypt_legacy_api_keys(conn)

        logger.info("数据库初始化完成（pgvector 扩展 + 所有表）")
    except Exception as e:
        import os
        logger.error(f"数据库连接或初始化失败！请检查 PostgreSQL 是否启动及连接配置。错误概要: {e}")
        os._exit(1)
