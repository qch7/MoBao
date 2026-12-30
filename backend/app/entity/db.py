"""SQLAlchemy ORM 模型 — 对应 PostgreSQL 数据表"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, Boolean, Computed, DateTime, ForeignKey, Index, text
from sqlalchemy.dialects.postgresql import UUID, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector
from app.database import Base
from app.config import settings
from app.services.secret_box import EncryptedString


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> uuid.UUID:
    return uuid.uuid4()


# ─── 0. 用户 ──────────────────────────────────────────────

class DBUser(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    username: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )
    display_name: Mapped[str] = mapped_column(
        String(200), nullable=False, default=""
    )
    hashed_password: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
    is_admin: Mapped[bool] = mapped_column(
        Boolean, default=False
    )
    email: Mapped[str] = mapped_column(
        String(200), nullable=False, default=""
    )
    phone: Mapped[str] = mapped_column(
        String(50), nullable=False, default=""
    )
    bio: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    avatar: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    sessions: Mapped[list["DBChatSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    uploaded_files: Mapped[list["DBUploadedFile"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    outputed_files: Mapped[list["DBOutputedFile"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    personal_libraries: Mapped[list["DBPersonalLibrary"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
        order_by="DBPersonalLibrary.created_at",
    )
    teacher_profiles: Mapped[list["DBTeacherProfile"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
        order_by="DBTeacherProfile.created_at",
    )
    api_keys: Mapped[list["DBUserApiKey"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
        order_by="DBUserApiKey.created_at",
    )


# ─── 0.5 教师身份卡 ────────────────────────────────────────

class DBTeacherProfile(Base):
    __tablename__ = "teacher_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(100), nullable=False, default=""
    )
    grade: Mapped[str] = mapped_column(
        String(50), nullable=False, default=""
    )
    subject: Mapped[str] = mapped_column(
        String(50), nullable=False, default=""
    )
    gender: Mapped[str] = mapped_column(
        String(10), nullable=False, default=""
    )
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teaching_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    region: Mapped[str] = mapped_column(
        String(100), nullable=False, default=""
    )
    teaching_styles: Mapped[list] = mapped_column(JSONB, default=list)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # 关系
    user: Mapped["DBUser"] = relationship(back_populates="teacher_profiles")

    # 索引
    __table_args__ = (
        Index("idx_teacher_profiles_user_id", "user_id"),
    )


# ─── 0.6 用户 API Key 配置 ─────────────────────────────────

class DBUserApiKey(Base):
    __tablename__ = "user_api_keys"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(
        String(50), nullable=False, default=""
    )
    provider_name: Mapped[str] = mapped_column(
        String(100), nullable=False, default=""
    )
    # 加密存储（enc:v1: 前缀），读取时自动解密
    api_key: Mapped[str] = mapped_column(
        EncryptedString(500), nullable=False, default=""
    )
    base_url: Mapped[str] = mapped_column(
        String(500), nullable=False, default=""
    )
    model_name: Mapped[str] = mapped_column(
        String(100), nullable=False, default=""
    )
    model_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="text"
    )
    config_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="default"
    )
    notes: Mapped[str] = mapped_column(
        String(500), nullable=False, default=""
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # 关系
    user: Mapped["DBUser"] = relationship(back_populates="api_keys")

    # 索引
    __table_args__ = (
        Index("idx_user_api_keys_user_id", "user_id"),
    )


# ─── 0.7 用户偏好设置 ─────────────────────────────────────

class DBUserPreference(Base):
    """用户级偏好（每个用户一行），目前包括 PPT 生成引擎的选择。"""
    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    # agent / codex / python-pptx；为空表示跟随服务器默认（PPT_ENGINE）
    ppt_engine: Mapped[str | None] = mapped_column(String(32), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


# ─── 1. 对话会话 ───────────────────────────────────────────

class DBChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(
        String(255), nullable=False, default="新课件对话"
    )
    teaching_intent: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    knowledge_source: Mapped[str] = mapped_column(String(20), default="system", nullable=False)
    library_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    rag_context: Mapped[str | None] = mapped_column(Text, nullable=True, default="")
    blueprint: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # 关系
    user: Mapped["DBUser | None"] = relationship(back_populates="sessions")
    messages: Mapped[list["DBChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DBChatMessage.created_at",
    )
    courseware_results: Mapped[list["DBCoursewareResult"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )
    session_rag_chunks: Mapped[list["DBSessionRAGChunk"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DBSessionRAGChunk.created_at",
    )
    long_term_rag_chunks: Mapped[list["DBLongTermRAGChunk"]] = relationship(
        back_populates="source_session",
        cascade="all, delete-orphan",
        order_by="DBLongTermRAGChunk.created_at",
    )

    __table_args__ = (
        Index("idx_sessions_user", "user_id"),
        Index("idx_sessions_updated", text("updated_at DESC")),
        Index("idx_sessions_pinned", "is_pinned", text("pinned_at DESC"), text("updated_at DESC")),
    )


# ─── 2. 对话消息 ───────────────────────────────────────────

class DBChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed")
    reply_to_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="SET NULL"), nullable=True,
    )
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachments: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    session: Mapped["DBChatSession"] = relationship(back_populates="messages")
    __table_args__ = (
        Index("idx_messages_session_time", "session_id", "created_at"),
        Index("uq_chat_messages_reply", "reply_to_id", unique=True),
    )


# ─── 3. 上传文件 ───────────────────────────────────────────

class DBUploadedFile(Base):
    __tablename__ = "uploaded_files"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(Text, default="")
    extracted_content: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    user: Mapped["DBUser | None"] = relationship(back_populates="uploaded_files")

    __table_args__ = (
        Index("idx_uploaded_files_user", "user_id"),
        Index("idx_uploaded_files_session", "session_id"),
    )


# ─── 3.5 产出文件 ─────────────────────────────────────────

class DBOutputedFile(Base):
    __tablename__ = "outputed_files"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    courseware_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("courseware_results.id", ondelete="SET NULL"),
        nullable=True,
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # ── 版本树 + 副产物绑定 ──
    parent_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("outputed_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    primary_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("outputed_files.id", ondelete="CASCADE"),
        nullable=True,
    )
    user_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    user: Mapped["DBUser | None"] = relationship(back_populates="outputed_files")
    courseware: Mapped["DBCoursewareResult | None"] = relationship(back_populates="output_files")
    parent_file: Mapped["DBOutputedFile | None"] = relationship(
        remote_side=[id],
        foreign_keys=[parent_file_id],
    )
    primary_file: Mapped["DBOutputedFile | None"] = relationship(
        remote_side=[id],
        foreign_keys=[primary_file_id],
    )

    __table_args__ = (
        Index("idx_outputed_files_user", "user_id"),
        Index("idx_outputed_files_session_time", "session_id", text("created_at DESC")),
        # 同一主产物最多绑定一个脚本；主产物的 seq 在同会话、同类型内唯一
        Index("uq_outputed_files_primary_script", "primary_file_id", unique=True,
              postgresql_where=text("primary_file_id IS NOT NULL AND kind = 'script'")),
        Index("uq_outputed_files_seq", "session_id", "kind", "seq", unique=True,
              postgresql_where=text("primary_file_id IS NULL AND seq > 0")),
        Index("idx_outputed_files_parent", "parent_file_id"),
        Index("idx_outputed_files_primary", "primary_file_id"),
        Index("idx_outputed_files_session_kind", "session_id", "kind", "created_at"),
    )


# ─── 4. 课件生成结果 ──────────────────────────────────────

class DBCoursewareResult(Base):
    __tablename__ = "courseware_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    session: Mapped["DBChatSession"] = relationship(back_populates="courseware_results")
    output_files: Mapped[list["DBOutputedFile"]] = relationship(
        back_populates="courseware",
        cascade="all, delete-orphan",
        order_by="DBOutputedFile.created_at",
    )

    __table_args__ = (
        Index("idx_courseware_session", "session_id"),
    )


class DBStorageCleanup(Base):
    """与文档删除事务一同提交的对象存储清理任务。"""

    __tablename__ = "storage_cleanup"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_new_uuid)
    bucket: Mapped[str] = mapped_column(String(100), nullable=False)
    object_name: Mapped[str] = mapped_column(String(1000), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    error_message: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (Index("uq_storage_cleanup_object", "bucket", "object_name", unique=True),)


class DBGenerationTask(Base):
    """持久化生成队列。每个会话最多有一个排队或运行中的任务。"""

    __tablename__ = "generation_tasks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=_new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    courseware_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("courseware_results.id", ondelete="CASCADE"), nullable=False
    )
    retry_of_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("generation_tasks.id", ondelete="SET NULL"), unique=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    stage: Mapped[str] = mapped_column(String(100), nullable=False, default="等待生成")
    request_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    steps: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text)
    worker_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recovery_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("idx_generation_tasks_queue", "status", "created_at"),
        Index("idx_generation_tasks_session", "session_id", "created_at"),
        Index(
            "uq_generation_tasks_active_session", "session_id", unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
    )


# ─── 4.6 序号计数器（版本树 seq 分配） ───────────────────────

class DBFileSeqCounter(Base):
    __tablename__ = "file_seq_counters"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True
    )
    kind: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )
    next_seq: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1
    )


# ─── 5. 系统知识库文档 ────────────────────────────────────────

class DBKnowledgeDocument(Base):
    """系统知识库文档（所有用户共享）"""
    __tablename__ = "knowledge_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    indexed_chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    index_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    index_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    chunks: Mapped[list["DBKnowledgeChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


# ─── 6. 系统知识库向量块 (pgvector) ───────────────────────────

class DBKnowledgeChunk(Base):
    """系统知识库向量块"""
    __tablename__ = "knowledge_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(
        Vector(settings.EMBEDDING_DIMENSIONS), nullable=True
    )
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    document: Mapped["DBKnowledgeDocument"] = relationship(back_populates="chunks")

    __table_args__ = (
        Index("idx_chunks_doc_id", "doc_id"),
    )


# ─── 7. 个人知识库 ────────────────────────────────────────

class DBPersonalLibrary(Base):
    """个人知识库（用户可创建多个）"""
    __tablename__ = "personal_libraries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    share_code: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    user: Mapped["DBUser"] = relationship(back_populates="personal_libraries")
    documents: Mapped[list["DBPersonalLibraryDocument"]] = relationship(
        back_populates="library",
        cascade="all, delete-orphan",
        order_by="DBPersonalLibraryDocument.created_at",
    )

    __table_args__ = (
        Index("idx_personal_libraries_user_id", "user_id"),
    )


# ─── 8. 个人知识库文档 ────────────────────────────────────────

class DBPersonalLibraryDocument(Base):
    """个人知识库文档"""
    __tablename__ = "personal_library_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    library_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("personal_libraries.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    indexed_chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    index_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    index_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    library: Mapped["DBPersonalLibrary"] = relationship(back_populates="documents")
    chunks: Mapped[list["DBPersonalLibraryChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_personal_library_documents_library_id", "library_id"),
        Index("idx_personal_library_documents_user_id", "user_id"),
    )


# ─── 9. 个人知识库向量块 ────────────────────────────────────────

class DBPersonalLibraryChunk(Base):
    """个人知识库向量块"""
    __tablename__ = "personal_library_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    doc_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("personal_library_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(
        Vector(settings.EMBEDDING_DIMENSIONS), nullable=True
    )
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    document: Mapped["DBPersonalLibraryDocument"] = relationship(back_populates="chunks")

    __table_args__ = (
        Index("idx_personal_library_chunks_doc_id", "doc_id"),
    )


class DBSessionRAGChunk(Base):
    __tablename__ = "session_rag_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(
        Vector(settings.EMBEDDING_DIMENSIONS), nullable=True
    )
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    session: Mapped["DBChatSession"] = relationship(back_populates="session_rag_chunks")

    __table_args__ = (
        Index("idx_session_rag_chunks_session_id", "session_id"),
    )

class DBLongTermRAGChunk(Base):
    __tablename__ = "long_term_rag_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(
        Vector(settings.EMBEDDING_DIMENSIONS), nullable=True
    )
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    source_session: Mapped["DBChatSession"] = relationship(back_populates="long_term_rag_chunks")

    __table_args__ = (
        Index("idx_long_term_rag_chunks_user_id", "user_id"),
    )

# ─── 9 RAG 知识库-PDF ──────────────────────────────────────

class DBRAGDocument(Base):
    """PDF 文档主表"""
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    file_name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    file_path: Mapped[str] = mapped_column(
        String(512), nullable=False, unique=True
    )
    grade: Mapped[str | None] = mapped_column(String(50), nullable=True)
    subject: Mapped[str | None] = mapped_column(String(50), nullable=True)
    total_pages: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    # 关系
    pages: Mapped[list["DBRAGPage"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DBRAGPage.page_num",
    )


class DBRAGPage(Base):
    """PDF 页面表"""
    __tablename__ = "pages"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    doc_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_num: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    image_path: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    ocr_text: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    # 关键词检索用；由数据库根据 ocr_text 自动维护
    tsv = mapped_column(
        TSVECTOR, Computed("to_tsvector('simple', coalesce(ocr_text, ''))", persisted=True), deferred=True,
    )
    create_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    document: Mapped["DBRAGDocument"] = relationship(
        back_populates="pages"
    )

    patches: Mapped[list["DBRAGPagePatch"]] = relationship(
        back_populates="page",
        cascade="all, delete-orphan",
    )

    # 索引：每个文档内页码唯一
    __table_args__ = (
        Index("idx_pages_doc_id_page_num", "doc_id", "page_num", unique=True),
        Index("idx_pages_tsv", "tsv", postgresql_using="gin"),
    )


class DBRAGPagePatch(Base):
    """图像块向量表（pgvector）"""
    __tablename__ = "page_patches"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    page_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    patch_idx: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    embedding: Mapped[list[float]] = mapped_column(
        Vector(128), nullable=False
    )

    # 关系
    page: Mapped["DBRAGPage"] = relationship(back_populates="patches")

    # 索引：每个页面内图像块索引唯一
    __table_args__ = (
        Index("idx_page_patches_page_id_patch_idx", "page_id", "patch_idx", unique=True),
        Index(
            "idx_page_patches_embedding", "embedding", postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_l2_ops"},
        ),
    )
