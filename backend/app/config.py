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
    LLM_MAX_TOKENS: int = 8192            # 单次输出上限；教案等长 JSON 在 4096 下经常被截断
    LLM_MAX_TOKENS_RETRY_CAP: int = 32768  # JSON 输出被截断时自动加倍重试的上限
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
    PDF_SEARCH_MODEL_PATH: Optional[str] = None      # ColQwen2 模型目录，默认 app/models/colqwen2-v1.0-merged
    TEXTBOOK_DIR: str = "./data/textbooks"           # scripts/import_textbooks.py 生成的页面截图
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
    # 未配置时自动生成随机密钥并保存到 data/.jwt_secret（见文件末尾 _ensure_jwt_secret）
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_DAYS: int = 7

    # 初始管理员：只有配置了 ADMIN_PASSWORD 才会在启动时创建，不再内置默认密码
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: Optional[str] = None

    # 注册与登录防护
    ALLOW_REGISTRATION: bool = True             # 公网部署且只给固定用户使用时建议关闭
    LOGIN_MAX_FAILURES: int = 10                # 同一 IP + 用户名在窗口内允许的失败次数
    LOGIN_FAILURE_WINDOW_SECONDS: int = 900
    REGISTER_MAX_PER_IP: int = 5                # 同一 IP 在窗口内允许的注册次数
    REGISTER_WINDOW_SECONDS: int = 3600
    TRUST_PROXY_HEADERS: bool = False           # 位于可信反向代理之后时开启，按 X-Forwarded-For 识别客户端 IP

    # 用户自定义模型地址：默认只允许公网地址，防止被用来探测内网（SSRF）。
    # 本机运行 Ollama / vLLM 等本地模型时设为 true。
    ALLOW_PRIVATE_MODEL_ENDPOINTS: bool = False

    # 用户 API Key 加密存储密钥（Fernet）。未配置时自动生成并保存到 data/.data_key——丢失后已保存的 Key 无法解密
    DATA_ENCRYPTION_KEY: Optional[str] = None

    # 是否开放 /docs、/redoc 接口文档
    ENABLE_API_DOCS: bool = True

    # 请求限制
    MAX_UPLOAD_MB: int = 50          # 单个上传文件大小上限
    TTS_MAX_CHARS: int = 1000        # 单次语音合成的最大字数
    GENERATION_DAILY_LIMIT_PER_USER: int = 20   # 每个用户 24 小时内可新建的生成和修改任务数，0 表示不限
    CHAT_DAILY_LIMIT_PER_USER: int = 200        # 每个用户 24 小时内可发送的对话消息数，0 表示不限

    # MinIO 配置
    MINIO_ENDPOINT: str = "localhost:9010"
    MINIO_ACCESS_KEY: str = "admin"
    MINIO_SECRET_KEY: str = "12345678"
    MINIO_SECURE: bool = False
    # 浏览器访问公开头像的前缀，例如反向代理下的 "/storage"；为空时直接使用 MINIO_ENDPOINT
    MINIO_PUBLIC_BASE_URL: Optional[str] = None
    MINIO_BUCKET_AVATAR: str = "avatars"
    MINIO_BUCKET_FILES: str = "uploads"
    MINIO_BUCKET_KNOWLEDGE: str = "knowledge"

    # PPT 生成引擎（用户可在前端「模型配置」中选择，未选择时使用 PPT_ENGINE；所选引擎不可用或失败时回退到 python-pptx）
    # agent：自研 Agent 引擎——大模型通过工具逐页编写 pptxgenjs 页面模块，在 Node 权限沙箱中构建，
    #        根据构建报告（报错 / 重叠 / 越界 / 文字溢出）自行修正
    # codex：Codex CLI 编写完整 pptxgenjs 脚本（需安装并登录 Codex CLI，且 CODEX_ENABLED=true）
    # python-pptx：直接用固定模板生成，速度最快
    PPT_ENGINE: str = "agent"
    PPT_RUNTIME_DIR: str = "./pptxgenjs"         # pptxgenjs 运行时（node_modules + pptxgenjs_helpers）
    PPT_SCRIPT_TIMEOUT: int = 120                # 单次构建 / 执行脚本的超时（秒）
    PPT_SCRIPT_MAX_MEMORY_MB: int = 1024         # 生成脚本的 V8 堆上限
    # Node.js < 25 的权限模型不限制网络，默认拒绝执行生成脚本（回退到 python-pptx）；
    # 仅在本机开发等可信环境下设为 true
    PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION: bool = False

    # 默认随 API 启动独立生成 Worker，生产环境可关闭后单独运行 app.workers.courseware。
    GENERATION_WORKER_ENABLED: bool = True
    GENERATION_WORKER_CONCURRENCY: int = 2       # 单个 Worker 同时执行的任务数（受模型并发额度与机器内存限制）
    GENERATION_TASK_TIMEOUT: int = 2700

    # Agent 引擎
    PPT_AGENT_MODEL: Optional[str] = None        # 为空时使用用户的 ppt_agent / default 模型配置或 LLM_MODEL；模型需支持工具调用
    PPT_AGENT_MAX_STEPS: int = 60                # Agent 最多与模型交互的轮数
    PPT_AGENT_MAX_TOKENS: int = 16384            # Agent 单次输出上限（一次写多页代码）；模型不接受时自动降到 LLM_MAX_TOKENS
    PPT_AGENT_TIMEOUT: int = 900                 # 单次 PPT 生成的总时长上限（秒）

    # Codex 引擎
    # Codex 的 prompt 包含用户可控内容（教学意图、上传文档、RAG、搜索结果），存在提示注入风险，
    # 服务器默认不开放；开启前请确认运行环境是隔离的。
    CODEX_ENABLED: bool = False
    CODEX_TIMEOUT: int = 1200                    # Codex 执行超时（秒）= 20 分钟
    CODEX_SANDBOX: str = "workspace-write"       # read-only / workspace-write；不要用 danger-full-access
    CODEX_NETWORK_ACCESS: bool = False           # workspace-write 下是否允许 Codex 执行的命令联网
    CODEX_MODEL: str = ""                        # 为空则使用 Codex 账号的默认模型

    # --- langsmith 工作流追踪配置 ---
    LANGSMITH_ENABLED: bool = False
    LANGSMITH_PROJECT: str = "MoBao-Project"
    LANGCHAIN_API_KEY: Optional[str] = None

    # Redis 配置
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: Optional[str] = None
    REDIS_DB: int = 0

    # Prompt 调试配置（会把完整 prompt 打到日志，含用户数据，默认关闭）
    PROMPT_DEBUG_ENABLED: bool = False
    PROMPT_DEBUG_MAX_CHARS: int = 12000
    
    # 会话与记忆配置
    SESSION_EXPIRE_SECONDS: int = 3600 * 24 * 7  # 7天
    MEMORY_WINDOW_SIZE: int = 5  # 滑动窗口大小
    SUMMARY_THRESHOLD: int = 3  # 触发摘要的阈值

    class Config:
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"


settings = Settings()

# 旧版本写死在仓库里的默认密钥，视同未配置
_LEGACY_JWT_SECRETS = {"ink-scholar-secret-key-change-in-production", "your-secret-key-here"}


def create_secret_file_once(path: Path, candidate: str) -> str:
    """原子地创建密钥文件并返回其中的值；已有其他进程先写入时沿用对方的值。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        import time

        for _ in range(50):  # 等待对方写完
            stored = path.read_text(encoding="utf-8").strip()
            if stored:
                return stored
            time.sleep(0.1)
        raise RuntimeError(f"密钥文件 {path} 为空，请删除后重启")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(candidate)
    return candidate


def _ensure_jwt_secret() -> None:
    """JWT 密钥未配置（或仍是公开的默认值）时，生成随机密钥并持久化，重启后保持不变。"""
    if settings.JWT_SECRET_KEY and settings.JWT_SECRET_KEY not in _LEGACY_JWT_SECRETS:
        return

    secret_file = BASE_DIR / "data" / ".jwt_secret"
    if secret_file.is_file():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            settings.JWT_SECRET_KEY = stored
            return

    import secrets

    settings.JWT_SECRET_KEY = create_secret_file_once(secret_file, secrets.token_urlsafe(48))


_ensure_jwt_secret()

# 确保必要的目录存在
for dir_path in [settings.UPLOAD_DIR, settings.OUTPUT_DIR, settings.KNOWLEDGE_DIR]:
    os.makedirs(dir_path, exist_ok=True)
