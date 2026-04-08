"""
技能插件系统 — 动态能力扩展点
"""

import logging

from app.agents.skills.base import SkillBase
from app.agents.skills.registry import SkillRegistry, skill_registry

logger = logging.getLogger(__name__)

__all__ = ["SkillBase", "SkillRegistry", "skill_registry"]


def register_all_skills() -> None:
    """注册所有内置技能插件。"""
    from app.agents.skills.summarizers import (
        PDFSummarizerSkill,
        WordSummarizerSkill,
        TextSummarizerSkill,
    )

    for skill_cls in [PDFSummarizerSkill, WordSummarizerSkill, TextSummarizerSkill]:
        skill_registry.register(skill_cls())

    logger.info("All built-in skills registered: %s", [s.name for s in skill_registry.list_all()])


register_all_skills()
