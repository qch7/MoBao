"""运行方式为 python -m app.workers.courseware，也可由 API 自动管理。"""
import asyncio
import logging
import sys
import uuid

from app.config import settings
from app.database import engine
from app.services.generation_tasks import claim_task, recover_tasks, run_task
from app.services.knowledge_index import index_next_document
from app.services.storage_cleanup import process_storage_cleanup

logger = logging.getLogger(__name__)


def _log_task_result(job: asyncio.Task) -> None:
    if job.cancelled():
        return
    exc = job.exception()
    if exc is not None:
        logger.error("生成任务协程异常退出", exc_info=exc)


async def _serve_maintenance():
    """知识库索引与存储清理，独立循环，不占用生成任务的名额也不阻塞领取任务。"""
    while True:
        try:
            await process_storage_cleanup()
            if await index_next_document():
                continue
        except Exception:
            logger.exception("知识库索引或存储清理失败，稍后重试")
            await asyncio.sleep(5)
        await asyncio.sleep(2)


async def serve(worker_id, concurrency=None):
    """同一 Worker 内最多并发执行 concurrency 个任务；每个任务各自心跳续约。"""
    slots = max(1, concurrency or settings.GENERATION_WORKER_CONCURRENCY)
    running: set[asyncio.Task] = set()
    maintenance = asyncio.create_task(_serve_maintenance())
    try:
        while True:
            try:
                await recover_tasks()
                while len(running) < slots:
                    task = await claim_task(worker_id)
                    if task is None:
                        break
                    job = asyncio.create_task(run_task(task))
                    job.add_done_callback(_log_task_result)
                    running.add(job)
            except Exception:
                logger.exception("生成 Worker 处理失败，稍后重试")
                await asyncio.sleep(5)
                continue
            if running:
                done, _ = await asyncio.wait(running, timeout=2, return_when=asyncio.FIRST_COMPLETED)
                running.difference_update(done)
            else:
                await asyncio.sleep(2)
    finally:
        maintenance.cancel()
        for job in running:
            job.cancel()
        # run_task 在取消时会把任务交还队列，等它们收尾后再释放连接池
        await asyncio.gather(maintenance, *running, return_exceptions=True)
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    worker_id = uuid.UUID(sys.argv[1]) if len(sys.argv) > 1 else uuid.uuid4()
    asyncio.run(serve(worker_id))
