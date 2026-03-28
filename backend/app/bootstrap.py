import logging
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
)


def configure_logging() -> logging.Logger:
    # ---------- 日志目录：按 年/月/日 组织，每次启动新文件 ----------
    now = datetime.now()
    # BASE_DIR 是 backend/ 目录，BASE_DIR.parent 是项目根目录，这样前后端日志都在一个地方
    log_dir = BASE_DIR.parent / "logs" / now.strftime("%Y") / now.strftime("%m") / now.strftime("%d")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"backend_{now.strftime('%H-%M-%S')}.log"

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter(fmt))

    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        handlers=[logging.StreamHandler(sys.stderr), file_handler],
        force=True,
    )
    logger = logging.getLogger("app")
    logger.setLevel(logging.INFO)
    return logger


app_logger = configure_logging()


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
    await init_db()
    await seed_admin_user()
    await pdf_page_toolset.preload_model()
    yield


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
        allow_origins=settings.CORS_ORIGINS,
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
