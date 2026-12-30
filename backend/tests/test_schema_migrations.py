"""表结构只有一个来源：空库升级后必须与 ORM 完全一致，旧库升级后必须能正常使用。"""
import unittest
import uuid

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

import app.entity.db  # noqa: F401
from app.config import settings
from app.database import Base
from app.services.schema_migrations import upgrade_schema


class SchemaMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # 独立临时库：结构比对会看到 search_path 上的全部表，不能与开发库共用 public
        self.database = "mobao_schema_test_" + uuid.uuid4().hex
        self.admin = create_async_engine(settings.DATABASE_URL, isolation_level="AUTOCOMMIT")
        async with self.admin.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{self.database}"'))
        self.engine = create_async_engine(make_url(settings.DATABASE_URL).set(database=self.database))
        async with self.engine.begin() as connection:
            await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    async def asyncTearDown(self):
        await self.engine.dispose()
        async with self.admin.connect() as connection:
            await connection.execute(text(f'DROP DATABASE "{self.database}" WITH (FORCE)'))
        await self.admin.dispose()

    async def upgrade(self):
        async with self.engine.begin() as connection:
            await connection.run_sync(upgrade_schema)

    async def differences(self):
        def compare(connection):
            context = MigrationContext.configure(connection, opts={"compare_type": True})
            return compare_metadata(context, Base.metadata)

        async with self.engine.connect() as connection:
            return await connection.run_sync(compare)

    async def test_empty_database_matches_the_models(self):
        await self.upgrade()
        await self.upgrade()
        self.assertEqual(await self.differences(), [])

    async def test_database_from_before_alembic_is_completed(self):
        async with self.engine.begin() as connection:
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
            for statement in (
                "ALTER TABLE chat_messages DROP COLUMN status, DROP COLUMN reply_to_id",
                "ALTER TABLE chat_sessions DROP COLUMN knowledge_source, DROP COLUMN library_id",
                "DROP TABLE generation_tasks, storage_cleanup, user_preferences",
                "DROP INDEX uq_outputed_files_seq, idx_sessions_user",
                "INSERT INTO chat_sessions (id, title, is_pinned, created_at, updated_at) "
                "VALUES (gen_random_uuid(), 'legacy', false, now(), now())",
            ):
                await connection.execute(text(statement))
        await self.upgrade()
        async with self.engine.connect() as connection:
            row = (await connection.execute(text("SELECT title, knowledge_source FROM chat_sessions"))).one()
            self.assertEqual(tuple(row), ("legacy", "system"))
        self.assertEqual(await self.differences(), [])


if __name__ == "__main__":
    unittest.main()
