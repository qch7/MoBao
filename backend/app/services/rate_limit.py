"""登录 / 注册的进程内滑动窗口限流。

单进程部署即可生效；多进程或多实例部署时每个进程各自计数，需要在网关层再加一道限流。
"""
from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from app.config import settings


class SlidingWindowLimiter:
    def __init__(self, max_keys: int = 50_000):
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._max_keys = max_keys

    def _prune(self, key: str, window: float, now: float) -> deque[float]:
        events = self._events.get(key)
        if events is None:
            if len(self._events) >= self._max_keys:
                # 简单兜底：键过多时丢弃最早的一半，防止被随机用户名撑爆内存
                for stale in list(self._events)[: self._max_keys // 2]:
                    self._events.pop(stale, None)
            events = self._events[key] = deque()
        while events and now - events[0] > window:
            events.popleft()
        return events

    def retry_after(self, key: str, limit: int, window: float) -> int:
        """已达上限时返回需等待的秒数，否则返回 0。"""
        if limit <= 0:
            return 0
        now = time.monotonic()
        with self._lock:
            events = self._prune(key, window, now)
            if len(events) < limit:
                return 0
            return max(1, int(window - (now - events[0])) + 1)

    def hit(self, key: str, window: float) -> None:
        now = time.monotonic()
        with self._lock:
            self._prune(key, window, now).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)


auth_limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def raise_if_limited(key: str, limit: int, window: float, message: str) -> None:
    wait = auth_limiter.retry_after(key, limit, window)
    if wait:
        raise HTTPException(status_code=429, detail=f"{message}，请 {wait} 秒后再试", headers={"Retry-After": str(wait)})
