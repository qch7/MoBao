"""应用配置模块

所有配置项在此定义默认值，可通过 .env 文件覆盖。
.env 文件只需放敏感信息（如 API Key）和需要覆盖默认值的项。
"""
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional
import os

# 项目根目录 (backend/)
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """应用配置 — 以下为默认值，.env 中的同名变量会覆盖"""
    # 应用基础配置
    APP_NAME: str = "多模态AI互动式教学智能体"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # 大模型供应商 (deepseek / qianwen / openai / doubao / kimi / siliconflow / minimax / other)
    LLM_PROVIDER: str = "qianwen"

    # 大模型配置 (支持 OpenAI 兼容接口)
    # DeepSeek:  base_url=https://api.deepseek.com        model=deepseek-chat
    # 通义千问:  base_url=https://dashscope.aliyuncs.com/compatible-mode/v1  model=qwen-plus / qwen-turbo / qwen-max
    # 智谱GLM:   base_url=https://open.bigmodel.cn/api/paas/v4/             model=glm-4 / glm-4-flash / glm-3-turbo
    # OpenAI:    base_url=https://api.openai.com/v1        model=gpt-4o / gpt-4o-mini
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    LLM_MODEL: str = "qwen-plus"
    LLM_MAX_TOKENS: int = 4096
    LLM_TEMPERATURE: float = 0.7

    # Embedding 模型配置
    # 通义千问 Embedding: model=text-embedding-v3  (与 LLM 共用 base_url 和 api_key)
    # 如需独立配置，可设置 EMBEDDING_API_KEY 和 EMBEDDING_BASE_URL
    EMBEDDING_API_KEY: Optional[str] = None
    EMBEDDING_BASE_URL: Optional[str] = None
    EMBEDDING_MODEL: str = "text-embedding-v3"
    EMBEDDING_DIMENSIONS: int = 1024  # text-embedding-v3 默认维度

    # 图像模型配置
    IMAGE_API_KEY: Optional[str] = None
    IMAGE_BASE_URL: Optional[str] = None
    IMAGE_MODEL: str = "wanx-v1"
    IMAGE_PROVIDER: str = "qianwen"

    # 视频模型配置
    VIDEO_API_KEY: Optional[str] = None
    VIDEO_BASE_URL: Optional[str] = None
    VIDEO_MODEL: str = ""
    VIDEO_PROVIDER: str = ""

    # 音频模型配置
    AUDIO_API_KEY: Optional[str] = None
    AUDIO_BASE_URL: Optional[str] = None
    AUDIO_MODEL: str = ""
    AUDIO_PROVIDER: str = ""

    # 百度语音识别（供 video_summarizer_baidu 使用）
    BAIDU_SPEECH_API_KEY: Optional[str] = None
    BAIDU_SPEECH_SECRET_KEY: Optional[str] = None
    BAIDU_SPEECH_CUID: str = "edu-agent"

    # RAG 配置
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    RAG_TOP_K: int = 5
    PDF_SEARCH_MODEL_PATH: Optional[str] = None
    SERPAPI_API_KEY: Optional[str] = None
    TAVILY_API_KEY: Optional[str] = None
    TAVILY_SEARCH_DEPTH: str = "basic"
    TAVILY_MAX_RESULTS: int = 5
    SESSION_RAG_ENABLED: bool = True
    SESSION_RAG_TRIGGER_TURNS: int = 6
    SESSION_RAG_TOP_K: int = 4
    CROSS_SESSION_RAG_ENABLED: bool = True
    CROSS_SESSION_RAG_TOP_K: int = 4
    SESSION_RAG_TIME_DECAY_DAYS: int = 14
    SESSION_RAG_CANDIDATE_MULTIPLIER: int = 3

    # 是否开启流式输出
    ENABLE_STREAMING: bool = True

    # 文件存储
    UPLOAD_DIR: str = "./data/uploads"
    OUTPUT_DIR: str = "./data/outputs"
    KNOWLEDGE_DIR: str = "./data/knowledge_base"

    # 数据库配置（敏感信息，应在 .env 中配置）
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/edu_agent"

    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: list = ["http://localhost:5173", "http://localhost:3000"]

    # JWT 认证配置
    JWT_SECRET_KEY: str = "ink-scholar-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_DAYS: int = 7

    # MinIO 配置
    MINIO_ENDPOINT: str = "localhost:9010"
    MINIO_ACCESS_KEY: str = "admin"
    MINIO_SECRET_KEY: str = "12345678"
    MINIO_SECURE: bool = False
    MINIO_BUCKET_AVATAR: str = "avatars"
    MINIO_BUCKET_FILES: str = "uploads"
    MINIO_BUCKET_KNOWLEDGE: str = "knowledge"

    # Codex CLI 配置（用于 PPT 生成）
    CODEX_WORKSPACE: str = "./pptxgenjs"        # Codex 工作目录（含 pptxgenjs_helpers）
    CODEX_TIMEOUT: int = 1200                    # Codex 执行超时（秒）= 20 分钟
    CODEX_SANDBOX: str = "danger-full-access"       # Codex sandbox 模式
    CODEX_MODEL: str = "gpt-5.3-codex"

    # --- langsmith 工作流追踪配置 ---
    LANGSMITH_ENABLED: bool = False
    LANGSMITH_PROJECT: str = "MoBao-Project"
    LANGCHAIN_API_KEY: Optional[str] = None

    # Redis 配置
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None
    REDIS_DB: int = 0

    # Prompt 调试配置
    PROMPT_DEBUG_ENABLED: bool = True
    PROMPT_DEBUG_MAX_CHARS: int = 12000
    
    # 会话与记忆配置
    SESSION_EXPIRE_SECONDS: int = 3600 * 24 * 7  # 7天
    MEMORY_WINDOW_SIZE: int = 5  # 滑动窗口大小
    SUMMARY_THRESHOLD: int = 3  # 触发摘要的阈值

    class Config:
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"


settings = Settings()

# 确保必要的目录存在
for dir_path in [settings.UPLOAD_DIR, settings.OUTPUT_DIR, settings.KNOWLEDGE_DIR]:
    os.makedirs(dir_path, exist_ok=True)
