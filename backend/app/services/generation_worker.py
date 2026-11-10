"""随 API 生命周期管理独立 Worker，退出后回收执行中的任务。"""
import asyncio
import logging
import os
import subprocess
import sys
import uuid
from datetime import datetime

from app.config import BASE_DIR
from app.services.generation_tasks import recover_tasks
from app.services.managed_process import stop_process_tree

logger = logging.getLogger(__name__)


async def supervise_worker(state=None):
    while True:
        worker_id = uuid.uuid4()
        process = None
        now = datetime.now()
        log_dir = BASE_DIR.parent / "logs" / now.strftime("%Y/%m/%d")
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"worker_{now.strftime('%H-%M-%S')}_{worker_id.hex[:8]}.log"
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
        try:
            with log_path.open("ab") as log_file:
                # Windows 下 Uvicorn --reload 使用 SelectorEventLoop，进程等待放在线程中。
                process = subprocess.Popen(
                    [sys.executable, "-m", "app.workers.courseware", str(worker_id)],
                    cwd=str(BASE_DIR), stdin=subprocess.DEVNULL,
                    stdout=log_file, stderr=subprocess.STDOUT, **options,
                )
                if state is not None:
                    state.generation_worker = process
                logger.info("生成 Worker 已启动 | pid=%s | log=%s", process.pid, log_path)
                await asyncio.to_thread(process.wait)
                logger.warning("生成 Worker 已退出，准备重启 | exit=%s", process.returncode)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("生成 Worker 启动或运行失败")
        finally:
            if state is not None:
                state.generation_worker = None
            if process:
                await stop_process_tree(process)
            try:
                await recover_tasks(worker_id)
            except Exception:
                logger.exception("回收生成任务失败，将由心跳超时机制回收")
        await asyncio.sleep(3)
