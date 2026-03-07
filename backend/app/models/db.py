"""SQLAlchemy ORM 模型 — 对应 PostgreSQL 数据表"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector
from app.database import Base
from app.config import settings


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
    # 教师身份信息
    gender: Mapped[str | None] = mapped_column(
        String(20), nullable=True, default=None
    )
    age: Mapped[int | None] = mapped_column(
        Integer, nullable=True, default=None
    )
    grade_levels: Mapped[list | None] = mapped_column(
        JSONB, nullable=True, default=None
    )  # 教授的年级，如：["初一", "初二", "初三"]
    subjects: Mapped[list | None] = mapped_column(
        JSONB, nullable=True, default=None
    )  # 教授的学科，如：["数学", "物理"]
    teaching_style: Mapped[str | None] = mapped_column(
        String(500), nullable=True, default=None
    )  # 教学风格描述
    bio: Mapped[str | None] = mapped_column(
        Text, nullable=True, default=None
    )  # 个人简介
    avatar_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True, default=None
    )  # 头像URL
    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True, default=None
    )  # 电话
    school: Mapped[str | None] = mapped_column(
        String(200), nullable=True, default=None
    )  # 所属学校
    department: Mapped[str | None] = mapped_column(
        String(100), nullable=True, default=None
    )  # 所属部门
    teaching_experience: Mapped[int | None] = mapped_column(
        Integer, nullable=True, default=None
    )  # 教学年限
    certifications: Mapped[list | None] = mapped_column(
        JSONB, nullable=True, default=None
    )  # 资格认证，如：["高级教师", "骨干教师"]
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )  # 信息更新时间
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
    knowledge_documents: Mapped[list["DBKnowledgeDocument"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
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
    attachments: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    session: Mapped["DBChatSession"] = relationship(back_populates="messages")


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
    ppt_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    word_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    game_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    ppt_outline: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    lesson_plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    session: Mapped["DBChatSession"] = relationship(back_populates="courseware_results")


# ─── 5. 知识库文档 ────────────────────────────────────────

class DBKnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=_new_uuid
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    # 关系
    user: Mapped["DBUser | None"] = relationship(back_populates="knowledge_documents")
    chunks: Mapped[list["DBKnowledgeChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


# ─── 6. 知识库向量块 (pgvector) ───────────────────────────

class DBKnowledgeChunk(Base):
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

    # 关系
    document: Mapped["DBKnowledgeDocument"] = relationship(back_populates="chunks")

    # 索引
    __table_args__ = (
        Index("idx_chunks_doc_id", "doc_id"),
    )
