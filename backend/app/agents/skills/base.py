"""
SkillBase 抽象基类

所有技能插件（如 game_skill、quiz_skill）均应继承此基类。
"""

from abc import ABC, abstractmethod
from typing import Any, Dict


class SkillBase(ABC):
    """技能插件的抽象接口"""

    @property
    @abstractmethod
    def name(self) -> str:
        """技能的唯一标识名称"""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """技能描述，用于 LLM 选择时的参考"""
        ...

    @abstractmethod
    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """执行技能，返回结果字典"""
        ...
