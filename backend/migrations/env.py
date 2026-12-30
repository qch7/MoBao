"""Alembic 入口：应用启动时复用已有连接，命令行执行时自行连接。"""
import asyncio

from alembic import context
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

import app.entity.db  # noqa: F401 — 注册全部模型
from app.config import settings
from app.database import Base


def run(connection) -> None:
    # 版本记录固定在当前 schema，避免 search_path 含多个 schema 时读到别人的版本而跳过迁移
    schema = connection.scalar(text("SELECT current_schema()"))
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_type=True, version_table_schema=schema,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_from_command_line() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(run)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("不支持离线生成 SQL：基线迁移需要检查现有表结构")

provided = context.config.attributes.get("connection")
if provided is not None:
    run(provided)
else:
    asyncio.run(run_from_command_line())
