"""探测基础依赖，模型配置状态与实际服务连通状态分别展示。"""
import asyncio
from pathlib import Path

import httpx
from sqlalchemy import text

from app.config import BASE_DIR, settings
from app.database import engine
from app.services.redis_service import redis_manager


async def _check_database():
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


async def _check_redis():
    client = await redis_manager.connect()
    await client.ping()


async def _check_storage():
    scheme = "https" if settings.MINIO_SECURE else "http"
    async with httpx.AsyncClient(timeout=2, trust_env=False, verify=settings.MINIO_SECURE) as client:
        response = await client.get(f"{scheme}://{settings.MINIO_ENDPOINT}/minio/health/ready")
        response.raise_for_status()


async def _probe(component_id, label, check, failure_message):
    try:
        await asyncio.wait_for(check(), timeout=3)
        return {"id": component_id, "label": label, "status": "ready", "message": "连接正常"}
    except Exception:
        return {"id": component_id, "label": label, "status": "unavailable", "message": failure_message}


async def get_runtime_status(worker=None):
    components = list(await asyncio.gather(
        _probe("database", "数据库", _check_database, "检查 PostgreSQL 服务和 DATABASE_URL"),
        _probe("redis", "Redis", _check_redis, "检查 Redis 服务及连接配置，记忆缓存功能受限"),
        _probe("storage", "文件存储", _check_storage, "启动 MinIO 并检查 MINIO_ENDPOINT，上传功能受限"),
    ))
    embedding_available = bool(settings.EMBEDDING_BASE_URL) or settings.LLM_PROVIDER.lower() not in {"deepseek", "kimi"}
    components.append({
        "id": "embedding", "label": "Embedding", "status": "configured" if embedding_available else "unavailable",
        "message": "已配置，调用时验证模型与向量维度" if embedding_available else "配置独立的 Embedding 接口，知识库和记忆检索受限",
    })
    model_path = Path(settings.PDF_SEARCH_MODEL_PATH) if settings.PDF_SEARCH_MODEL_PATH else BASE_DIR / "app/models/colqwen2-v1.0-merged"
    if not model_path.is_absolute():
        model_path = BASE_DIR / model_path
    pdf_configured = model_path.is_dir() and (model_path / "config.json").is_file()
    components.append({
        "id": "pdf_model", "label": "PDF 视觉检索", "status": "configured" if pdf_configured else "unavailable",
        "message": "模型文件已配置，首次使用时加载" if pdf_configured else "配置 PDF_SEARCH_MODEL_PATH 指向本地模型目录",
    })
    if settings.GENERATION_WORKER_ENABLED:
        worker_ready = worker is not None and worker.returncode is None
        components.append({
            "id": "worker", "label": "生成 Worker", "status": "ready" if worker_ready else "unavailable",
            "message": "独立生成进程运行中" if worker_ready else "生成进程正在启动或恢复，任务会保留在队列中",
        })
    else:
        components.append({
            "id": "worker", "label": "生成 Worker", "status": "configured",
            "message": "外部 Worker 模式，请单独运行 python -m app.workers.courseware",
        })
    return {
        "status": "degraded" if any(item["status"] == "unavailable" for item in components) else "healthy",
        "provider": settings.LLM_PROVIDER, "model": settings.LLM_MODEL,
        "base_url": settings.LLM_BASE_URL, "components": components,
    }
