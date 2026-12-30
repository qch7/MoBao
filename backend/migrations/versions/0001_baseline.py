"""基线：建立全部表，并把 Alembic 之前的旧库补齐到同一结构

兼容三种起点：空库、由旧版 create_all 建立的库、由旧版 init_db.sql 建立的库。
"""
import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.config import BASE_DIR, settings

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Alembic 之前按文件名登记在 mobao_schema_migrations 的升级脚本
LEGACY_SCRIPTS = (
    "2026_11_10_chat_persistence.sql",
    "2026_11_10_knowledge_selection.sql",
    "2026_11_10_knowledge_index.sql",
)


def upgrade() -> None:
    # 只看当前 schema：search_path 含多个 schema 时，默认会把其他 schema 的同名表也算进来
    connection = op.get_bind()
    schema = connection.scalar(sa.text("SELECT current_schema()"))
    existing = set(sa.inspect(connection).get_table_names(schema=schema))
    _create_missing_tables()
    if "users" in existing:
        _run_legacy_scripts(existing)
    _create_missing_indexes()
    _prepare_textbook_tables(existing)


def downgrade() -> None:
    raise NotImplementedError("基线迁移不支持降级，请从备份恢复")


def _run_legacy_scripts(existing: set) -> None:
    connection = op.get_bind()
    applied = set()
    if "mobao_schema_migrations" in existing:
        applied = set(connection.execute(sa.text("SELECT version FROM mobao_schema_migrations")).scalars())
    for name in LEGACY_SCRIPTS:
        if name in applied:
            continue
        script = (BASE_DIR / "migrations" / "legacy" / name).read_text(encoding="utf-8")
        for statement in script.split(";"):
            if statement.strip():
                connection.exec_driver_sql(statement)


def _prepare_textbook_tables(existing: set) -> None:
    """教材页表可能有上千万行，已有的表只补列，不在启动时补建索引。"""
    op.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS grade VARCHAR(50)")
    op.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS subject VARCHAR(50)")
    op.execute(
        "ALTER TABLE pages ADD COLUMN IF NOT EXISTS tsv tsvector "
        "GENERATED ALWAYS AS (to_tsvector('simple', coalesce(ocr_text, ''))) STORED"
    )
    if "pages" not in existing:
        op.create_index('idx_pages_doc_id_page_num', 'pages', ['doc_id', 'page_num'], unique=True)
        op.create_index('idx_pages_tsv', 'pages', ['tsv'], postgresql_using='gin')
    if "page_patches" not in existing:
        op.create_index('idx_page_patches_embedding', 'page_patches', ['embedding'], postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_l2_ops'})
        op.create_index('idx_page_patches_page_id_patch_idx', 'page_patches', ['page_id', 'patch_idx'], unique=True)


def _create_missing_tables() -> None:
    op.create_table(
        'documents',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('file_name', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=512), nullable=False),
        sa.Column('grade', sa.String(length=50), nullable=True),
        sa.Column('subject', sa.String(length=50), nullable=True),
        sa.Column('total_pages', sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('file_path'),
        if_not_exists=True,
    )
    op.create_table(
        'file_seq_counters',
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('next_seq', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('session_id', 'kind'),
        if_not_exists=True,
    )
    op.create_table(
        'knowledge_documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('filename', sa.String(length=500), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('file_path', sa.String(length=1000), nullable=False),
        sa.Column('chunk_count', sa.Integer(), nullable=False),
        sa.Column('indexed_chunk_count', sa.Integer(), nullable=False),
        sa.Column('index_status', sa.String(length=20), nullable=False),
        sa.Column('index_error', sa.Text(), nullable=True),
        sa.Column('embedding_model', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'storage_cleanup',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('bucket', sa.String(length=100), nullable=False),
        sa.Column('object_name', sa.String(length=1000), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'users',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('username', sa.String(length=100), nullable=False),
        sa.Column('display_name', sa.String(length=200), nullable=False),
        sa.Column('hashed_password', sa.String(length=200), nullable=False),
        sa.Column('is_admin', sa.Boolean(), nullable=False),
        sa.Column('email', sa.String(length=200), nullable=False),
        sa.Column('phone', sa.String(length=50), nullable=False),
        sa.Column('bio', sa.Text(), nullable=False),
        sa.Column('avatar', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
        if_not_exists=True,
    )
    op.create_table(
        'chat_sessions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('teaching_intent', postgresql.JSONB(), nullable=True),
        sa.Column('knowledge_source', sa.String(length=20), nullable=False),
        sa.Column('library_id', sa.UUID(), nullable=True),
        sa.Column('rag_context', sa.Text(), nullable=True),
        sa.Column('blueprint', postgresql.JSONB(), nullable=True),
        sa.Column('is_pinned', sa.Boolean(), nullable=False),
        sa.Column('pinned_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'knowledge_chunks',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('doc_id', sa.UUID(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(settings.EMBEDDING_DIMENSIONS), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['doc_id'], ['knowledge_documents.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'pages',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('doc_id', sa.Integer(), nullable=False),
        sa.Column('page_num', sa.Integer(), nullable=False),
        sa.Column('image_path', sa.String(length=512), nullable=True),
        sa.Column('ocr_text', sa.Text(), nullable=True),
        sa.Column('tsv', postgresql.TSVECTOR(), sa.Computed("to_tsvector('simple', coalesce(ocr_text, ''))", persisted=True), nullable=True),
        sa.Column('create_time', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['doc_id'], ['documents.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'personal_libraries',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('is_default', sa.Boolean(), nullable=False),
        sa.Column('share_code', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'teacher_profiles',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('grade', sa.String(length=50), nullable=False),
        sa.Column('subject', sa.String(length=50), nullable=False),
        sa.Column('gender', sa.String(length=10), nullable=False),
        sa.Column('age', sa.Integer(), nullable=True),
        sa.Column('teaching_years', sa.Integer(), nullable=True),
        sa.Column('region', sa.String(length=100), nullable=False),
        sa.Column('teaching_styles', postgresql.JSONB(), nullable=False),
        sa.Column('is_default', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'user_api_keys',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('provider', sa.String(length=50), nullable=False),
        sa.Column('provider_name', sa.String(length=100), nullable=False),
        sa.Column('api_key', sa.String(length=500), nullable=False),
        sa.Column('base_url', sa.String(length=500), nullable=False),
        sa.Column('model_name', sa.String(length=100), nullable=False),
        sa.Column('model_type', sa.String(length=50), nullable=False),
        sa.Column('config_type', sa.String(length=50), nullable=False),
        sa.Column('notes', sa.String(length=500), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'user_preferences',
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('ppt_engine', sa.String(length=32), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id'),
        if_not_exists=True,
    )
    op.create_table(
        'chat_messages',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('reply_to_id', sa.UUID(), nullable=True),
        sa.Column('reasoning', sa.Text(), nullable=True),
        sa.Column('attachments', postgresql.JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['reply_to_id'], ['chat_messages.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'courseware_results',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'long_term_rag_chunks',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('source_session_id', sa.UUID(), nullable=False),
        sa.Column('turn_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(settings.EMBEDDING_DIMENSIONS), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['source_session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'page_patches',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('page_id', sa.Integer(), nullable=False),
        sa.Column('patch_idx', sa.Integer(), nullable=False),
        sa.Column('embedding', Vector(128), nullable=False),
        sa.ForeignKeyConstraint(['page_id'], ['pages.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'personal_library_documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('library_id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('filename', sa.String(length=500), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('file_path', sa.String(length=1000), nullable=False),
        sa.Column('chunk_count', sa.Integer(), nullable=False),
        sa.Column('indexed_chunk_count', sa.Integer(), nullable=False),
        sa.Column('index_status', sa.String(length=20), nullable=False),
        sa.Column('index_error', sa.Text(), nullable=True),
        sa.Column('embedding_model', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['library_id'], ['personal_libraries.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'session_rag_chunks',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('turn_index', sa.Integer(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(settings.EMBEDDING_DIMENSIONS), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'uploaded_files',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('filename', sa.String(length=500), nullable=False),
        sa.Column('file_type', sa.String(length=20), nullable=False),
        sa.Column('file_path', sa.String(length=1000), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('extracted_content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'generation_tasks',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('courseware_id', sa.UUID(), nullable=False),
        sa.Column('retry_of_id', sa.UUID(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('stage', sa.String(length=100), nullable=False),
        sa.Column('request_json', postgresql.JSONB(), nullable=False),
        sa.Column('steps', postgresql.JSONB(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('worker_id', sa.UUID(), nullable=True),
        sa.Column('heartbeat_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('recovery_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['courseware_id'], ['courseware_results.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['retry_of_id'], ['generation_tasks.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('retry_of_id'),
        if_not_exists=True,
    )
    op.create_table(
        'outputed_files',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('session_id', sa.UUID(), nullable=False),
        sa.Column('courseware_id', sa.UUID(), nullable=True),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('filename', sa.String(length=500), nullable=False),
        sa.Column('file_path', sa.String(length=1000), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('metadata_json', postgresql.JSONB(), nullable=True),
        sa.Column('parent_file_id', sa.UUID(), nullable=True),
        sa.Column('primary_file_id', sa.UUID(), nullable=True),
        sa.Column('user_prompt', sa.Text(), nullable=True),
        sa.Column('seq', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['courseware_id'], ['courseware_results.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['parent_file_id'], ['outputed_files.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['primary_file_id'], ['outputed_files.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['session_id'], ['chat_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )
    op.create_table(
        'personal_library_chunks',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('doc_id', sa.UUID(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('embedding', Vector(settings.EMBEDDING_DIMENSIONS), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['doc_id'], ['personal_library_documents.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )


def _create_missing_indexes() -> None:
    op.create_index('uq_storage_cleanup_object', 'storage_cleanup', ['bucket', 'object_name'], unique=True, if_not_exists=True)
    op.create_index('idx_sessions_pinned', 'chat_sessions', ['is_pinned', sa.literal_column('pinned_at DESC'), sa.literal_column('updated_at DESC')], if_not_exists=True)
    op.create_index('idx_sessions_updated', 'chat_sessions', [sa.literal_column('updated_at DESC')], if_not_exists=True)
    op.create_index('idx_sessions_user', 'chat_sessions', ['user_id'], if_not_exists=True)
    op.create_index('idx_chunks_doc_id', 'knowledge_chunks', ['doc_id'], if_not_exists=True)
    op.create_index('idx_personal_libraries_user_id', 'personal_libraries', ['user_id'], if_not_exists=True)
    op.create_index('ix_personal_libraries_share_code', 'personal_libraries', ['share_code'], unique=True, if_not_exists=True)
    op.create_index('idx_teacher_profiles_user_id', 'teacher_profiles', ['user_id'], if_not_exists=True)
    op.create_index('idx_user_api_keys_user_id', 'user_api_keys', ['user_id'], if_not_exists=True)
    op.create_index('idx_messages_session_time', 'chat_messages', ['session_id', 'created_at'], if_not_exists=True)
    op.create_index('uq_chat_messages_reply', 'chat_messages', ['reply_to_id'], unique=True, if_not_exists=True)
    op.create_index('idx_courseware_session', 'courseware_results', ['session_id'], if_not_exists=True)
    op.create_index('idx_long_term_rag_chunks_user_id', 'long_term_rag_chunks', ['user_id'], if_not_exists=True)
    op.create_index('idx_personal_library_documents_library_id', 'personal_library_documents', ['library_id'], if_not_exists=True)
    op.create_index('idx_personal_library_documents_user_id', 'personal_library_documents', ['user_id'], if_not_exists=True)
    op.create_index('idx_session_rag_chunks_session_id', 'session_rag_chunks', ['session_id'], if_not_exists=True)
    op.create_index('idx_uploaded_files_session', 'uploaded_files', ['session_id'], if_not_exists=True)
    op.create_index('idx_uploaded_files_user', 'uploaded_files', ['user_id'], if_not_exists=True)
    op.create_index('idx_generation_tasks_queue', 'generation_tasks', ['status', 'created_at'], if_not_exists=True)
    op.create_index('idx_generation_tasks_session', 'generation_tasks', ['session_id', 'created_at'], if_not_exists=True)
    op.create_index('uq_generation_tasks_active_session', 'generation_tasks', ['session_id'], unique=True, postgresql_where=sa.text("status IN ('queued', 'running')"), if_not_exists=True)
    op.create_index('idx_outputed_files_parent', 'outputed_files', ['parent_file_id'], if_not_exists=True)
    op.create_index('idx_outputed_files_primary', 'outputed_files', ['primary_file_id'], if_not_exists=True)
    op.create_index('idx_outputed_files_session_kind', 'outputed_files', ['session_id', 'kind', 'created_at'], if_not_exists=True)
    op.create_index('idx_outputed_files_session_time', 'outputed_files', ['session_id', sa.literal_column('created_at DESC')], if_not_exists=True)
    op.create_index('idx_outputed_files_user', 'outputed_files', ['user_id'], if_not_exists=True)
    op.create_index('uq_outputed_files_primary_script', 'outputed_files', ['primary_file_id'], unique=True, postgresql_where=sa.text("primary_file_id IS NOT NULL AND kind = 'script'"), if_not_exists=True)
    op.create_index('uq_outputed_files_seq', 'outputed_files', ['session_id', 'kind', 'seq'], unique=True, postgresql_where=sa.text('primary_file_id IS NULL AND seq > 0'), if_not_exists=True)
    op.create_index('idx_personal_library_chunks_doc_id', 'personal_library_chunks', ['doc_id'], if_not_exists=True)
