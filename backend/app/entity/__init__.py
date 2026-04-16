"""
模型包 — 统一导出入口

- app.models.db       : SQLAlchemy ORM 模型（数据库表）
- app.models.schemas  : Pydantic 模型（API 请求/响应 & 业务对象）

为保持向后兼容，可直接 from app.models import XXX
"""

# ── Pydantic schemas ─────────────────────────────────────
from app.entity.schemas import (  # noqa: F401
    MessageRole,
    FileType,
    CoursewareStatus,
    ChatMessage,
    ChatSession,
    ChatSessionUpdateRequest,
    TeachingIntent,
    UploadedFile,
    SlideContent,
    PptOutline,
    LessonPlan,
    CoursewareResult,
    ChatRequest,
    ChatResponse,
    GenerateRequest,
    ModifyRequest,
    GenerationManifest,
    KnowledgeUploadRequest,
    TeacherProfileCreate,
    TeacherProfileUpdate,
    TeacherProfileResponse,
    UserProfileUpdate,
    UserProfile,
    RegisterRequest,
    LoginRequest,
    UserInfo,
    TokenResponse,
)

# ── SQLAlchemy ORM 模型 ──────────────────────────────────
from app.entity.db import (  # noqa: F401
    DBUser,
    DBTeacherProfile,
    DBChatSession,
    DBChatMessage,
    DBUploadedFile,
    DBOutputedFile,
    DBCoursewareResult,
    DBFileSeqCounter,
    DBKnowledgeDocument,
    DBKnowledgeChunk,
    DBPersonalLibrary,
    DBPersonalLibraryDocument,
    DBPersonalLibraryChunk,
)
