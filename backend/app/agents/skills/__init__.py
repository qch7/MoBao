"""
技能插件系统 — 基于 SKILL.md 的自动发现 / 注册机制。

加载顺序：
    导入 app.agents.skills → 扫描当前目录下每个 `<skill_name>/SKILL.md`
    → 通过 loader.discover_skills 实例化 → 注册到 skill_registry
"""

from __future__ import annotations

import logging
from pathlib import Path

from app.agents.skills.base import SkillBase
from app.agents.skills.loader import discover_skills
from app.agents.skills.registry import SkillRegistry, skill_registry

logger = logging.getLogger(__name__)

__all__ = ["SkillBase", "SkillRegistry", "skill_registry"]


def _register_all_skills() -> None:
    skills_root = Path(__file__).parent
    skills = discover_skills(skills_root)
    for skill in skills:
        skill_registry.register(skill)
    logger.info(
        "All skills registered: %s", [s.name for s in skill_registry.list_all()]
    )


_register_all_skills()
