"""执行本轮起纳入自动升级的幂等迁移，记录已完成版本。"""
from sqlalchemy import text

from app.config import BASE_DIR

MIGRATIONS = (
    "2026_11_10_chat_persistence.sql", "2026_11_10_knowledge_selection.sql",
    "2026_11_10_knowledge_index.sql",
)


async def apply_migrations(connection):
    await connection.execute(text(
        "CREATE TABLE IF NOT EXISTS mobao_schema_migrations "
        "(version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
    ))
    for version in MIGRATIONS:
        applied = await connection.scalar(text("SELECT version FROM mobao_schema_migrations WHERE version=:version"), {"version": version})
        if applied:
            continue
        raw = await connection.get_raw_connection()
        await raw.driver_connection.execute((BASE_DIR / "migrations" / version).read_text(encoding="utf-8"))
        await connection.execute(text("INSERT INTO mobao_schema_migrations(version) VALUES (:version)"), {"version": version})
