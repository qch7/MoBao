"""表结构升级。唯一来源是 ORM 模型对应的 Alembic 迁移（backend/migrations/versions）。"""
from alembic import command
from alembic.config import Config

from app.config import BASE_DIR


def upgrade_schema(connection, revision: str = "head") -> None:
    """在调用方的连接和事务中升级，配合 conn.run_sync 使用。"""
    config = Config(str(BASE_DIR / "alembic.ini"))
    config.attributes["connection"] = connection
    command.upgrade(config, revision)
