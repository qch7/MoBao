"""
Skill loader —— 扫描 skills/ 下带 SKILL.md 的目录并注册到 skill_registry。

SKILL.md 是元数据真源（name / description / input_schema），handler.py 只提供 SkillBase 子类。
"""

from __future__ import annotations

import importlib
import inspect
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Type

import yaml
from pydantic import BaseModel, Field, create_model

from app.agents.skills.base import SkillBase

logger = logging.getLogger(__name__)


# ---------- frontmatter 解析 ----------

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def parse_frontmatter(md_text: str) -> Dict[str, Any]:
    """解析 SKILL.md 的 YAML frontmatter（首尾 `---` 之间）。"""
    match = _FRONTMATTER_RE.match(md_text)
    if not match:
        raise ValueError("SKILL.md 未找到 frontmatter 块 (--- ... ---)")
    data = yaml.safe_load(match.group(1)) or {}
    if not isinstance(data, dict):
        raise ValueError("SKILL.md frontmatter 不是字典")
    for key in ("name", "description"):
        if not data.get(key):
            raise ValueError(f"SKILL.md frontmatter 缺少必填字段: {key}")
    return data


# ---------- input_schema → Pydantic args model ----------

_TYPE_MAP = {
    "string": str,
    "integer": int,
    "number": float,
    "boolean": bool,
}


def build_args_model(skill_name: str, schema: Dict[str, Any]) -> Type[BaseModel]:
    """从 SKILL.md input_schema 构造 Pydantic v2 args model。

    Required 语义（契约 B）：
      - required=True 且无 default   → 真正必填 (Field(...))
      - required=True 且有 default   → 视作可选（default 赢），并 warning
      - required=False 或未指定       → 可选，类型自动加 | None
    """
    fields: Dict[str, Any] = {}
    for fname, spec in (schema or {}).items():
        type_key = spec.get("type", "string")
        if type_key not in _TYPE_MAP:
            raise ValueError(
                f"skill '{skill_name}' 字段 '{fname}' 的 type='{type_key}' 不受支持"
            )
        py_type = _TYPE_MAP[type_key]
        is_required = bool(spec.get("required", False))
        has_default = "default" in spec
        desc = spec.get("description", "")

        if is_required and has_default:
            logger.warning(
                "skill '%s' 字段 '%s' 同时声明 required=true 和 default，按可选处理",
                skill_name,
                fname,
            )
            is_required = False

        if is_required:
            fields[fname] = (py_type, Field(..., description=desc))
        else:
            default = spec["default"] if has_default else None
            fields[fname] = (py_type | None, Field(default=default, description=desc))

    model_name = f"{skill_name}_Args"
    if not fields:
        return create_model(model_name)
    return create_model(model_name, **fields)


# ---------- SkillBase 子类查找 ----------

def _find_skillbase_subclass(module) -> Type[SkillBase]:
    """在 module 中查找唯一的 SkillBase 子类。"""
    candidates: List[Type[SkillBase]] = []
    for _, obj in inspect.getmembers(module, inspect.isclass):
        if (
            issubclass(obj, SkillBase)
            and obj is not SkillBase
            and obj.__module__ == module.__name__
        ):
            candidates.append(obj)
    if not candidates:
        raise ValueError(f"module {module.__name__} 中未找到 SkillBase 子类")
    if len(candidates) > 1:
        raise ValueError(
            f"module {module.__name__} 中找到多个 SkillBase 子类: {[c.__name__ for c in candidates]}"
        )
    return candidates[0]


# ---------- 主发现函数 ----------

def discover_skills(skills_root: Path, package_prefix: str = "app.agents.skills") -> List[SkillBase]:
    """扫描 skills_root 下所有含 SKILL.md 的子目录并实例化 skill。

    降级语义（plan 契约）：
      - 单个 skill 失败 → error 日志 + 跳过
      - 候选非空但全部失败 → RuntimeError
      - 候选为空 → 返回空列表（不算失败）
    """
    skills: List[SkillBase] = []
    failures: List[str] = []

    candidates = sorted(
        [
            d for d in skills_root.iterdir()
            if d.is_dir() and (d / "SKILL.md").exists()
        ],
        key=lambda d: d.name,
    )

    for subdir in candidates:
        try:
            meta = parse_frontmatter((subdir / "SKILL.md").read_text(encoding="utf-8"))
            module = importlib.import_module(f"{package_prefix}.{subdir.name}.handler")
            skill_cls = _find_skillbase_subclass(module)
            skill = skill_cls(
                name=meta["name"],
                description=meta["description"],
                input_schema=meta.get("input_schema", {}),
                skill_dir=subdir,
            )
            skills.append(skill)
            logger.info("Skill 加载成功 | dir=%s | name=%s", subdir.name, skill.name)
        except Exception as exc:
            logger.error(
                "Skill 加载失败 | dir=%s | err=%s", subdir.name, exc, exc_info=True
            )
            failures.append(subdir.name)

    if not skills and candidates:
        raise RuntimeError(f"所有 skill 加载失败: {failures}")
    if failures:
        logger.warning(
            "部分 skill 被跳过: %s | 成功: %s",
            failures,
            [s.name for s in skills],
        )
    return skills
