"""Pydantic 数据模型定义 — API 请求/响应 & 业务对象"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum
import uuid


# ============ 枚举类型 ============

class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class FileType(str, Enum):
    PDF = "pdf"
    WORD = "word"
    PPT = "ppt"
    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    OTHER = "other"


class CoursewareStatus(str, Enum):
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"


# ============ 对话相关 ============

class ChatMessage(BaseModel):
    """单条对话消息"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    role: MessageRole
    content: str
    reasoning: Optional[str] = None
    status: str = "completed"
    timestamp: datetime = Field(default_factory=datetime.now)
    attachments: List[str] = Field(default_factory=list)  # 关联的文件ID列表


class ActiveMemoryItem(BaseModel):
    """用户显式保存的会话级记忆。"""
    id: str
    content: str
    created_at: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BoundProfileSummary(BaseModel):
    """会话绑定的身份卡简要信息。"""
    id: str
    name: str
    grade: str = ""
    subject: str = ""
    region: str = ""
    teaching_styles: List[str] = Field(default_factory=list)


class ChatSession(BaseModel):
    """对话会话"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str = "新课件对话"
    messages: List[ChatMessage] = Field(default_factory=list)
    teaching_intent: Optional["TeachingIntent"] = None
    knowledge_source: str = "system"
    library_id: Optional[str] = None
    active_memories: List[ActiveMemoryItem] = Field(default_factory=list)
    bound_profile: Optional[BoundProfileSummary] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class ChatSessionUpdateRequest(BaseModel):
    """更新会话（置顶/重命名等）"""
    title: Optional[str] = None
    is_pinned: Optional[bool] = None


# ============ 教学意图 ============

class TeachingIntent(BaseModel):
    """结构化教学意图"""
    subject: str | None = None                    # 学科
    topic: str | None = None                      # 主题
    grade_level: str | None = None                # 年级/学段
    duration: str | None = None                   # 课时时长
    teaching_goals: List[str] = Field(default_factory=list)       # 教学目标
    knowledge_points: List[str] = Field(default_factory=list)     # 知识点清单
    key_points: List[str] = Field(default_factory=list)           # 重点
    difficult_points: List[str] = Field(default_factory=list)     # 难点
    teaching_methods: List[str] = Field(default_factory=list)     # 教学方法
    interaction_design: List[str] = Field(default_factory=list)   # 互动设计思路
    style_preference: str | None = None           # 风格偏好
    additional_notes: str | None = None           # 其他备注
    is_complete: bool = False            # 是否信息完整


# ============ 文件相关 ============

class UploadedFile(BaseModel):
    """上传的文件信息"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    filename: str
    file_type: FileType
    file_path: str
    file_size: int = 0
    description: str = ""                # 教师描述的用途（如"参照此PDF的格式"）
    extracted_content: str = ""          # 提取的文本内容
    uploaded_at: datetime = Field(default_factory=datetime.now)


# ============ 课件相关 ============

class SlideContent(BaseModel):
    """单页幻灯片内容"""
    slide_number: int
    layout: str = "content"              # title, content, section, summary, two_column
    title: str = ""
    content: List[str] = Field(default_factory=list)       # 正文要点
    notes: str = ""                      # 演讲备注
    image_prompt: str = ""               # 图片生成提示词


class PptOutline(BaseModel):
    """PPT大纲"""
    title: str
    subtitle: str = ""
    author: str = ""
    slides: List[SlideContent] = Field(default_factory=list)


class LessonPlan(BaseModel):
    """教案结构"""
    title: str
    subject: str = ""
    grade_level: str = ""
    duration: str = ""
    teaching_goals: List[str] = Field(default_factory=list)
    teaching_focus: str = ""
    teaching_difficulty: str = ""
    teaching_methods: List[str] = Field(default_factory=list)
    teaching_process: List[Dict[str, Any]] = Field(default_factory=list)
    classroom_activities: List[str] = Field(default_factory=list)
    homework: List[str] = Field(default_factory=list)
    reflection: str = ""


class CoursewareResult(BaseModel):
    """课件生成结果"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    status: CoursewareStatus = CoursewareStatus.PENDING
    ppt_path: Optional[str] = None
    word_path: Optional[str] = None
    game_path: Optional[str] = None
    ppt_outline: Optional[PptOutline] = None
    lesson_plan: Optional[LessonPlan] = None
    created_at: datetime = Field(default_factory=datetime.now)
    error_message: Optional[str] = None


# ============ API 请求/响应 ============

class ChatRequest(BaseModel):
    """对话请求"""
    session_id: Optional[str] = None
    message: str
    file_ids: List[str] = Field(default_factory=list)
    selected_profile_id: Optional[str] = None
    knowledge_source: Literal["system", "personal", "all", "none"] = "system"
    library_id: Optional[uuid.UUID] = None
    skill_mode: Optional[str] = None  # "parent_comm" | "error_analysis" | None


class ChatResponse(BaseModel):
    """对话响应"""
    session_id: str
    message: str
    teaching_intent: Optional[TeachingIntent] = None
    is_intent_complete: bool = False
    suggested_actions: List[str] = Field(default_factory=list)
    current_stage: str = ""
    next_best_action: str = ""
    plan_steps: List[str] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    user_confirmation_required: bool = False
    tool_summary: str = ""
    tool_sources: List[str] = Field(default_factory=list)
    active_memories: List[ActiveMemoryItem] = Field(default_factory=list)
    bound_profile: Optional[BoundProfileSummary] = None


class GenerateRequest(BaseModel):
    """课件生成请求"""
    session_id: uuid.UUID
    generate_ppt: bool = True
    generate_word: bool = True
    generate_game: bool = False
    game_type: str = "quiz"              # quiz, matching, sorting
    mode: str = "fast"                   # fast, deep_research
    enable_web_search: bool = False
    enable_ai_image: bool = False


class ModifyRequest(BaseModel):
    """修改请求"""
    session_id: str
    courseware_id: Optional[str] = None
    target_file_id: Optional[str] = None             # edit 时指定基于哪个文件版本
    target_ppt_file_id: Optional[str] = None         # modify 时指定 PPT 父节点
    target_word_file_id: Optional[str] = None        # modify 时指定 Word 父节点
    target_kind: str = "ppt"                         # 'ppt', 'word', 'game' 等
    modification: str                                # 教师的修改意见


class GenerationManifest(BaseModel):
    """生成器统一返回的产物清单"""
    primary: str                                     # 主产物路径（.pptx / .docx / .html）
    kind: str                                        # "ppt" / "word" / "game"
    assets: Dict[str, List[str]] = Field(default_factory=dict)  # {"script": ["x.js"], "image": ["a.png"]}
    metadata: Optional[Dict[str, Any]] = None        # 主产物的元数据（PPT 大纲 / 教案结构等）


class KnowledgeUploadRequest(BaseModel):
    """知识库上传请求"""
    description: str = ""


# ============ 教师身份卡 ============

class TeacherProfileCreate(BaseModel):
    """创建身份卡"""
    name: str
    grade: str = ""
    subject: str = ""
    gender: str = ""
    age: Optional[int] = None
    teaching_years: Optional[int] = None
    region: str = ""
    teaching_styles: List[str] = Field(default_factory=list)
    is_default: bool = False


class TeacherProfileUpdate(BaseModel):
    """更新身份卡"""
    name: str
    grade: str = ""
    subject: str = ""
    gender: str = ""
    age: Optional[int] = None
    teaching_years: Optional[int] = None
    region: str = ""
    teaching_styles: List[str] = Field(default_factory=list)


class TeacherProfileResponse(BaseModel):
    """身份卡响应"""
    id: str
    name: str
    grade: str
    subject: str
    gender: str
    age: Optional[int]
    teaching_years: Optional[int]
    region: str
    teaching_styles: List[str]
    is_default: bool
    created_at: datetime
    updated_at: datetime


# ============ API 密钥配置 ============

def mask_api_key(key: str) -> str:
    """脱敏 API Key，仅显示前4后4位"""
    if not key or len(key) <= 8:
        return "****"
    return key[:4] + "****" + key[-4:]


class ApiKeyCreate(BaseModel):
    """创建 API Key 配置"""
    model_config = {"protected_namespaces": ()}
    provider: str          # qianwen / deepseek / openai / other
    provider_name: str     # 显示名称
    api_key: str = ""
    base_url: str
    model_name: str
    model_type: str = "text"      # text, image, vision, video, audio, embedding
    config_type: str = "default"  # default, interviewer, supervisor, architect, multimodal_parser, rag_agent
    notes: str = ""
    is_active: bool = False
    import_from_id: Optional[str] = None


class ApiKeyUpdate(BaseModel):
    """更新 API Key 配置"""
    model_config = {"protected_namespaces": ()}
    provider: str
    provider_name: str
    api_key: Optional[str] = None   # None 表示不修改
    base_url: str
    model_name: str
    model_type: Optional[str] = None
    config_type: Optional[str] = None
    notes: Optional[str] = None


class ApiKeyResponse(BaseModel):
    """API Key 配置响应（脱敏）"""
    model_config = {"protected_namespaces": ()}
    id: str
    provider: str
    provider_name: str
    api_key_masked: str       # 脱敏后的 key
    base_url: str
    model_name: str
    model_type: str
    config_type: str
    notes: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ============ 认证 & 用户 ============

class RegisterRequest(BaseModel):
    """注册请求"""
    username: str
    password: str
    display_name: Optional[str] = None


class LoginRequest(BaseModel):
    """登录请求"""
    username: str
    password: str


class UserInfo(BaseModel):
    """用户基本信息"""
    id: str
    username: str
    display_name: str
    is_admin: bool = False
    avatar: Optional[str] = None


class UserProfileUpdate(BaseModel):
    """更新个人信息"""
    display_name: str = ""
    email: str = ""
    phone: str = ""
    bio: str = ""
    avatar: Optional[str] = None


class UserProfile(BaseModel):
    """完整用户资料（个人中心）"""
    id: str
    username: str
    display_name: str
    email: str
    phone: str
    bio: str
    avatar: Optional[str] = None
    teacher_profiles: List[TeacherProfileResponse] = Field(default_factory=list)


class TokenResponse(BaseModel):
    """登录/注册响应"""
    access_token: str
    token_type: str = "bearer"
    user: UserInfo
