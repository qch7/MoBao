"""进程内的后台任务：同一个 key 的任务按提交顺序执行，不同 key 互不等待。

只用于丢了也不影响已保存数据的工作（例如记忆归档）；必须完成的工作应放进数据库队列。
"""
import asyncio
import logging
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)


class BackgroundJobs:
    def __init__(self):
        self._latest: dict[str, asyncio.Task] = {}
        self._running: set[asyncio.Task] = set()

    def submit(self, key: str, job: Callable[[], Awaitable[None]]) -> asyncio.Task:
        previous = self._latest.get(key)

        async def run():
            if previous is not None:
                await asyncio.wait({previous})
            try:
                await job()
            except Exception:
                logger.exception("后台任务失败 | key=%s", key)

        task = asyncio.create_task(run())
        self._latest[key] = task
        self._running.add(task)  # 事件循环只持有弱引用，这里保证任务不被回收

        def finished(done):
            self._running.discard(done)
            if self._latest.get(key) is done:
                del self._latest[key]

        task.add_done_callback(finished)
        return task

    async def drain(self, timeout: float | None = None) -> None:
        """等待所有任务结束；超时后取消剩余任务。"""
        deadline = None if timeout is None else asyncio.get_running_loop().time() + timeout
        while self._running:
            remaining = None if deadline is None else deadline - asyncio.get_running_loop().time()
            if remaining is not None and remaining <= 0:
                break
            await asyncio.wait(set(self._running), timeout=remaining)
        leftover = set(self._running)
        for task in leftover:
            task.cancel()
        if leftover:
            logger.warning("有 %s 个后台任务未在限定时间内完成，已取消", len(leftover))
            await asyncio.gather(*leftover, return_exceptions=True)


background_jobs = BackgroundJobs()
