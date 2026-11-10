"""运行方式为 python -m app.workers.courseware，也可由 API 自动管理。"""
import asyncio
import logging
import sys
import uuid

from app.database import engine
from app.services.generation_tasks import claim_task, recover_tasks, run_task
from app.services.storage_cleanup import process_storage_cleanup

logger = logging.getLogger(__name__)


async def serve(worker_id):
    try:
        while True:
            try:
                await recover_tasks()
                await process_storage_cleanup()
                task = await claim_task(worker_id)
                if task:
                    await run_task(task)
                else:
                    await asyncio.sleep(2)
            except Exception:
                logger.exception("生成 Worker 处理失败，稍后重试")
                await asyncio.sleep(5)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    worker_id = uuid.UUID(sys.argv[1]) if len(sys.argv) > 1 else uuid.uuid4()
    asyncio.run(serve(worker_id))
