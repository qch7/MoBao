import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.agents.tools import pdf_page_toolset
from app.config import settings, BASE_DIR
from app.database import init_db
from app.routers import (
    auth_router,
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
    from app.services.auth_service import hash_password

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(DBUser).where(DBUser.username == "admin"))
        if not result.scalar_one_or_none():
            admin = DBUser(
                username="admin",
                display_name="管理员",
                hashed_password=hash_password("toor"),
                is_admin=True,
            )
            session.add(admin)
            await session.commit()
            app_logger.info("已创建默认管理员用户 admin")
        else:
            app_logger.info("管理员用户已存在，跳过创建")


@asynccontextmanager
async def app_lifespan(application: FastAPI):
    from app.services.redis_service import redis_manager
    
    await init_db()
    await seed_admin_user()
    await pdf_page_toolset.preload_model()
    
    try:
        await redis_manager.connect()
        app_logger.info("Redis 连接已建立")
    except Exception as e:
        app_logger.warning(f"Redis 连接失败，将使用降级模式: {e}")
    
    yield
    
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


def register_middleware(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],   # 允许所有源（仅开发测试）
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(log_requests)


def register_routes(app: FastAPI) -> None:
    app.include_router(auth_router.router)
    app.include_router(profile_router.router)
    app.include_router(chat_router.router)
    app.include_router(graph_chat_router.router)
    app.include_router(file_router.router)
    app.include_router(courseware_router.router)
    app.include_router(knowledge_router.router)
    app.include_router(workspace_router.router)
    app.include_router(TTS_router.router)

def register_static_mounts(app: FastAPI) -> None:
    app.mount("/outputs", StaticFiles(directory=settings.OUTPUT_DIR), name="outputs")


def register_system_routes(app: FastAPI) -> None:
    @app.get("/")
    async def root():
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "status": "running",
        }

    @app.get("/api/health")
    async def health_check():
        return {
            "status": "healthy",
            "provider": settings.LLM_PROVIDER,
            "model": settings.LLM_MODEL,
            "base_url": settings.LLM_BASE_URL,
        }


def create_app() -> FastAPI:
    configure_langsmith()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="多模态 AI 互动式教学智能体 - 以教师教学思路为核心的课件共创系统",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=app_lifespan,
    )
    register_middleware(app)
    register_routes(app)
    register_static_mounts(app)
    register_system_routes(app)
    return app
