"""
技能注册中心

支持动态注册、枚举和获取已注册的技能插件。
"""

from __future__ import annotations

import logging
from typing import Dict, List

from app.agents.skills.base import SkillBase

logger = logging.getLogger(__name__)


class SkillRegistry:
    """全局技能注册表"""

    def __init__(self) -> None:
        self._skills: Dict[str, SkillBase] = {}

    def register(self, skill: SkillBase) -> None:
        """注册一个技能插件"""
        self._skills[skill.name] = skill
        logger.info("Skill registered: %s", skill.name)

    def get(self, name: str) -> SkillBase:
        """根据名称获取已注册的技能"""
        try:
            return self._skills[name]
        except KeyError as exc:
            available = ", ".join(sorted(self._skills))
            raise KeyError(
                f"Unknown skill: {name}. Available: {available}"
            ) from exc

    def list_all(self) -> List[SkillBase]:
        """列出所有已注册的技能"""
        return list(self._skills.values())


# 全局单例
skill_registry = SkillRegistry()
