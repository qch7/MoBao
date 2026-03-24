"""
技能插件系统 — 动态能力扩展点
"""

from app.agents.skills.base import SkillBase
from app.agents.skills.registry import SkillRegistry

__all__ = ["SkillBase", "SkillRegistry"]
