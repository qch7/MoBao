"""移除个人知识库的 ivfflat 索引

旧版 init_db.sql 在空表上建立 lists=100 的 ivfflat 索引，默认只探测 1 个分区，
文档不多时会漏掉大部分结果。个人知识库规模小，精确检索既准确又足够快。
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 限定 schema：search_path 含多个 schema 时不能误删其他 schema 的同名索引
    schema = op.get_bind().scalar(sa.text("SELECT current_schema()"))
    op.drop_index("idx_personal_library_chunks_embedding", schema=schema, if_exists=True)


def downgrade() -> None:
    pass
