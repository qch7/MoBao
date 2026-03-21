"""多模态AI互动式教学智能体 - FastAPI主应用"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.database import init_db
from app.routers import chat_router, graph_chat_router, file_router, courseware_router, knowledge_router, auth_router, profile_router,workspace_router
from app.services.pdf_page_search_service import pdf_page_search_service

import sys

# 配置日志 - 使用 stderr 与 Uvicorn 保持一致，force=True 确保 reload 模式下也生效
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
    force=True,
)

app_logger = logging.getLogger("app")
app_logger.setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """应用生命周期：启动时初始化数据库 + 创建默认管理员"""
    await init_db()
    await seed_admin_user()
    await pdf_page_search_service.preload_model()
    yield


async def seed_admin_user():
    """创建默认管理员用户 admin / toor"""
    from sqlalchemy import select
    from app.database import AsyncSessionLocal
    from app.models.db import DBUser
    from app.services.auth import hash_password

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(DBUser).where(DBUser.username == "admin")
        )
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


# 创建应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="多模态AI互动式教学智能体 - 以教师教学思路为核心的课件共创系统",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

import time
from fastapi import Request

# CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    client_host = request.client.host if request.client else "127.0.0.1"
    
    app_logger.info(
        f'{client_host} - "{request.method} {request.url.path}" {response.status_code} {process_time:.3f}s'
    )
    return response

# 注册路由
app.include_router(auth_router.router)
app.include_router(profile_router.router)
app.include_router(chat_router.router)  # 保持旧有路由不变
app.include_router(graph_chat_router.router) # 新增基于 LangGraph 的路由
app.include_router(file_router.router)
app.include_router(courseware_router.router)
app.include_router(knowledge_router.router)
app.include_router(workspace_router.router)

# 挂载静态文件（生成的课件）
app.mount("/outputs", StaticFiles(directory=settings.OUTPUT_DIR), name="outputs")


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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=True)
