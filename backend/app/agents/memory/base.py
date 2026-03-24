"""
MemoryBackend 抽象基类

所有 memory 实现（如 buffer、summary、persistent）均应继承此基类。
"""

from abc import ABC, abstractmethod
from typing import Any, Dict


class MemoryBackend(ABC):
    """对话记忆后端的抽象接口"""

    @abstractmethod
    async def load(self, session_id: str) -> Dict[str, Any]:
        """加载指定会话的记忆上下文

        Returns:
            可直接合并到 SystemState.memory_context 的字典
        """
        ...

    @abstractmethod
    async def save(self, session_id: str, state: Dict[str, Any]) -> None:
        """将当前轮次的关键信息持久化"""
        ...

    @abstractmethod
    async def clear(self, session_id: str) -> None:
        """清除指定会话的记忆"""
        ...
