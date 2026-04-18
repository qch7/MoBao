"""
SkillBase 抽象基类

元数据 (name / description / input_schema) 由 loader 从 SKILL.md frontmatter 读取后
通过构造器注入，handler 子类只实现 execute()。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional


class SkillBase(ABC):
    """技能插件的抽象接口"""

    def __init__(
        self,
        *,
        name: str,
        description: str,
        input_schema: Optional[Dict[str, Any]] = None,
        skill_dir: Optional[Path] = None,
    ) -> None:
        self.name = name
        self.description = description
        self.input_schema: Dict[str, Any] = input_schema or {}
        self.skill_dir: Optional[Path] = skill_dir

    @abstractmethod
    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """
        执行技能，必须返回 dict。

        调用路径有两条（契约 C）：
          - LLM 工具路径：kwargs 来自 SKILL.md input_schema，含 _session_id / _file_ids / _llm_config
          - 程序内直调：kwargs 直接带 text / keyword / llm_config

        返回值必须是 dict；格式化成字符串由 tool_adapter._format_tool_output 统一处理。
        """
        ...
