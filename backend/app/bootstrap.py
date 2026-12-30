import asyncio
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings, BASE_DIR
from app.database import init_db
from app.services.background_jobs import background_jobs
from app.routers import (
    auth_router,
    generation_task_router,
    output_router,
    chat_router,
    courseware_router,
    file_router,
    graph_chat_router,
    knowledge_router,
    profile_router,
    workspace_router,
    TTS_router
)

try:
    from rich.logging import RichHandler
except Exception:  # pragma: no cover
    RichHandler = None


def configure_logging() -> logging.Logger:
    # ---------- 日志目录：按 年/月/日 组织，每次启动新文件 ----------
    now = datetime.now()
    log_dir = BASE_DIR.parent / "logs" / now.strftime("%Y") / now.strftime("%m") / now.strftime("%d")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"backend_{now.strftime('%H-%M-%S')}.log"

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

    # 文件日志：始终使用标准格式
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(fmt))

    # 控制台日志：优先使用 RichHandler 美化输出
    handlers: list[logging.Handler] = [file_handler]
    if RichHandler is not None:
        handlers.append(
            RichHandler(
                rich_tracebacks=True,
                show_time=True,
                show_level=True,
                show_path=False,
                markup=False,
            )
        )
    else:
        handlers.append(logging.StreamHandler(sys.stderr))

    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s" if RichHandler is not None else fmt,
        handlers=handlers,
        force=True,
    )
    logger = logging.getLogger("app")
    logger.setLevel(logging.INFO)
    return logger


app_logger = configure_logging()


def configure_langsmith() -> None:
    """根据 settings.LANGSMITH_ENABLED 配置 LangSmith 追踪环境变量。"""
    if settings.LANGSMITH_ENABLED:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_PROJECT"] = settings.LANGSMITH_PROJECT
        if not os.environ.get("LANGCHAIN_API_KEY") and settings.LANGCHAIN_API_KEY:
            os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
        app_logger.info("LangSmith 追踪已开启 | 项目: %s", settings.LANGSMITH_PROJECT)
    else:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        app_logger.info("LangSmith 追踪已关闭")


async def seed_admin_user() -> None:
    from sqlalchemy import select

    from app.database import AsyncSessionLocal
    from app.entity.db import DBUser
    from app.services.auth_service import LOCKED_PASSWORD_HASH, hash_password, verify_password

    username = settings.ADMIN_USERNAME
    password = settings.ADMIN_PASSWORD

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(DBUser).where(DBUser.username == username))
        admin = result.scalar_one_or_none()

        if admin is None:
            if not password:
                app_logger.warning(
                    "未配置 ADMIN_PASSWORD，跳过创建管理员账号（系统知识库上传需要管理员）"
                )
                return
            session.add(
                DBUser(
                    username=username,
                    display_name="管理员",
                    hashed_password=hash_password(password),
                    is_admin=True,
                )
            )
            await session.commit()
            app_logger.info("已创建管理员用户 %s", username)
            return

        # 旧版本自动创建的 admin/toor：默认密码公开在仓库里，必须替换
        is_locked = admin.hashed_password == LOCKED_PASSWORD_HASH
        uses_default = verify_password("toor", admin.hashed_password)
        if admin.is_admin and (is_locked or uses_default):
            if password:
                admin.hashed_password = hash_password(password)
                await session.commit()
                app_logger.warning("管理员 %s 的密码已更新为 ADMIN_PASSWORD", username)
            elif uses_default:
                admin.hashed_password = LOCKED_PASSWORD_HASH
                await session.commit()
                app_logger.error(
                    "管理员 %s 仍在使用公开的默认密码 toor，已锁定该账号；"
                    "请在 .env 中设置 ADMIN_PASSWORD 后重启以启用",
                    username,
                )
            else:
                app_logger.warning("管理员 %s 处于锁定状态，设置 ADMIN_PASSWORD 后重启即可启用", username)
        else:
            app_logger.info("管理员用户已存在，跳过创建")


# 这些供应商的 OpenAI 兼容接口没有 /embeddings
_PROVIDERS_WITHOUT_EMBEDDING = {"deepseek", "kimi"}


def warn_missing_embedding_config() -> None:
    """Embedding 默认复用 LLM 的地址；若该供应商没有 embedding 接口，启动时明确提示。"""
    if settings.EMBEDDING_BASE_URL:
        return
    if (settings.LLM_PROVIDER or "").lower() in _PROVIDERS_WITHOUT_EMBEDDING:
        app_logger.warning(
            "LLM 供应商 %s 不提供 embedding 接口，知识库检索、会话 RAG 和长期记忆检索将不可用。"
            "请在 .env 中单独配置 EMBEDDING_API_KEY / EMBEDDING_BASE_URL / EMBEDDING_MODEL"
            "（例如通义千问 text-embedding-v3，或硅基流动 BAAI/bge-m3）",
            settings.LLM_PROVIDER,
        )


def warn_insecure_defaults() -> None:
    """启动时提示仍在使用公开默认值的配置，监听公网地址时尤其危险。"""
    problems = []
    if (settings.MINIO_ACCESS_KEY, settings.MINIO_SECRET_KEY) == ("admin", "12345678"):
        problems.append("MinIO 仍在使用默认账号 admin/12345678")
    if "postgres:postgres@" in settings.DATABASE_URL:
        problems.append("数据库仍在使用默认密码 postgres")
    if settings.ALLOW_PRIVATE_MODEL_ENDPOINTS:
        problems.append("已允许用户填写内网模型地址（ALLOW_PRIVATE_MODEL_ENDPOINTS）")
    if settings.PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION:
        problems.append("已允许在不限制网络的 Node.js 上执行生成脚本")
    if not problems:
        return
    exposed = settings.HOST not in ("127.0.0.1", "localhost", "::1")
    log = app_logger.error if exposed else app_logger.warning
    for problem in problems:
        log("安全配置提醒：%s%s", problem, "（当前监听所有网卡，请在 .env 中修改）" if exposed else "")


def log_ppt_engines() -> None:
    """启动时列出各 PPT 引擎在本机是否可用，便于排查。"""
    from app.agents.services.ppt_engines import list_engines

    for engine in list_engines():
        if engine["available"]:
            app_logger.info("PPT 引擎 %s 可用%s", engine["id"], "（系统默认）" if engine["is_default"] else "")
        else:
            app_logger.info("PPT 引擎 %s 不可用：%s", engine["id"], engine["reason"])


@asynccontextmanager
async def app_lifespan(application: FastAPI):
    from app.services.redis_service import redis_manager
    from app.services.generation_worker import supervise_worker
    
    await init_db()
    await seed_admin_user()
    
    try:
        await redis_manager.connect()
        app_logger.info("Redis 连接已建立")
    except Exception as e:
        app_logger.warning(f"Redis 连接失败，将使用降级模式: {e}")

    warn_missing_embedding_config()
    warn_insecure_defaults()
    log_ppt_engines()

    worker = asyncio.create_task(supervise_worker(application.state)) if settings.GENERATION_WORKER_ENABLED else None
    try:
        yield
    finally:
        if worker:
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
        await background_jobs.drain(timeout=20)
        await redis_manager.disconnect()
        app_logger.info("Redis 连接已关闭")


async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time

    client_host = request.client.host if request.client else "127.0.0.1"
    app_logger.info(
        '%s - "%s %s" %s %.3fs',
        client_host,
        request.method,
        request.url.path,
        response.status_code,
        process_time,
    )
    return response


# 生成物（小游戏 HTML、SVG 等）由 LLM 产出，若在本站源下直接打开，其中的脚本就能读取登录令牌。
# 对 /outputs 和 /api 下返回的 HTML/SVG 加 CSP sandbox，使其运行在独立的不透明源中。
_ACTIVE_CONTENT_TYPES = ("text/html", "image/svg+xml", "application/xhtml+xml")


async def security_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/outputs/") or path.startswith("/api/"):
        content_type = response.headers.get("content-type", "").lower()
        if content_type.startswith(_ACTIVE_CONTENT_TYPES):
            response.headers["Content-Security-Policy"] = "sandbox allow-scripts allow-popups allow-modals"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


def register_middleware(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        # 只允许 .env 中 CORS_ORIGINS 列出的前端源（开发时前端经 Vite 代理同源访问，不受影响）
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(security_headers)
    app.middleware("http")(log_requests)


def register_routes(app: FastAPI) -> None:
    app.include_router(output_router.router)
    app.include_router(generation_task_router.router)
    app.include_router(auth_router.router)
    app.include_router(profile_router.router)
    app.include_router(chat_router.router)
    app.include_router(graph_chat_router.router)
    app.include_router(file_router.router)
    app.include_router(courseware_router.router)
    app.include_router(knowledge_router.router)
    app.include_router(workspace_router.router)
    app.include_router(TTS_router.router)

def register_system_routes(app: FastAPI) -> None:
    @app.get("/")
    async def root():
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs" if settings.ENABLE_API_DOCS else None,
            "status": "running",
        }

    @app.get("/api/health")
    async def health_check(request: Request):
        from app.services.runtime_status import get_runtime_status

        worker = getattr(request.app.state, "generation_worker", None)
        return await get_runtime_status(worker)


def create_app() -> FastAPI:
    configure_langsmith()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="多模态 AI 互动式教学智能体 - 以教师教学思路为核心的课件共创系统",
        docs_url="/docs" if settings.ENABLE_API_DOCS else None,
        redoc_url="/redoc" if settings.ENABLE_API_DOCS else None,
        openapi_url="/openapi.json" if settings.ENABLE_API_DOCS else None,
        lifespan=app_lifespan,
    )
    register_middleware(app)
    register_routes(app)
    register_system_routes(app)
    return app
