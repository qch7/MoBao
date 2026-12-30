"""模型客户端工厂：每次调用使用独立客户端，但共用 CA 证书。

httpx 默认每建一个客户端就同步加载一到多次证书，慢的机器要几秒，期间会阻塞整个事件循环。
"""
import asyncio
import ssl
from functools import lru_cache
from typing import Any, Optional

import httpx
from openai import AsyncOpenAI, DefaultAsyncHttpxClient


@lru_cache(maxsize=1)
def shared_ssl_context() -> ssl.SSLContext:
    return httpx.create_ssl_context()


class SharedCertAsyncClient(DefaultAsyncHttpxClient):
    """未显式关闭时在回收阶段释放连接，与 OpenAI SDK 默认客户端的行为一致。"""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(verify=shared_ssl_context(), **kwargs)

    def __del__(self) -> None:
        try:
            if not self.is_closed:
                asyncio.get_running_loop().create_task(self.aclose())
        except Exception:
            pass


def create_openai_client(api_key: Optional[str], base_url: Optional[str], **kwargs: Any) -> AsyncOpenAI:
    return AsyncOpenAI(api_key=api_key, base_url=base_url, http_client=SharedCertAsyncClient(), **kwargs)
