"""
将 SkillRegistry 中的每个技能适配为独立的 LangChain StructuredTool，
供 ChatAgent 的工具调用循环使用。

每个 skill → 一个 StructuredTool：
  - name / description 来自 SKILL.md frontmatter
  - args_schema 来自 SKILL.md input_schema（通过 loader.build_args_model 动态生成）
  - 闭包里注入 session_id / file_ids / llm_configs（带 `_` 前缀，不暴露给 LLM）
  - skill.execute() 返回的 dict 通过 _format_tool_output 统一格式化为 LLM 可读字符串
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

from langchain_core.tools import StructuredTool

from app.agents.skills.loader import build_args_model
from app.agents.skills.registry import skill_registry

logger = logging.getLogger(__name__)


def build_skill_tools(
    session_id: str,
    file_ids: list[str],
    llm_configs: Optional[Dict[str, Any]] = None,
) -> list[StructuredTool]:
    """把全部已注册 skill 构造成 StructuredTool 列表。"""
    tools: list[StructuredTool] = []
    for skill in skill_registry.list_all():
        try:
            tools.append(_make_tool(skill, session_id, file_ids, llm_configs))
        except Exception as exc:
            logger.error(
                "Skill 工具适配失败 | skill=%s | err=%s", skill.name, exc, exc_info=True
            )
    return tools


def _make_tool(skill, session_id, file_ids, llm_configs) -> StructuredTool:
    args_model = build_args_model(skill.name, skill.input_schema)

    async def _invoke(**kwargs) -> str:
        kwargs["_session_id"] = session_id
        kwargs["_file_ids"] = file_ids or []
        kwargs["_llm_config"] = (
            (llm_configs or {}).get("interviewer")
            or (llm_configs or {}).get("default")
        )
        try:
            result = await skill.execute(state={}, **kwargs)
        except Exception as exc:
            logger.error(
                "Skill 执行异常 | skill=%s | err=%s", skill.name, exc, exc_info=True
            )
            return _format_tool_output(skill.name, {"error": "execution_failed", "message": str(exc)})
        if not isinstance(result, dict):
            logger.warning(
                "Skill %s 返回了非 dict（违反契约 C）: %r", skill.name, type(result)
            )
            return str(result)
        return _format_tool_output(skill.name, result)

    return StructuredTool.from_function(
        coroutine=_invoke,
        name=skill.name,
        description=skill.description,
        args_schema=args_model,
    )


# ---------- 结果格式化（契约 E） ----------

_SUMMARIZER_NAMES = {"pdf_summarizer", "word_summarizer", "text_summarizer"}


def _format_tool_output(skill_name: str, result: Dict[str, Any]) -> str:
    """把 skill.execute() 的 dict 结果格式化成 LLM 可读的单一字符串。"""
    # 错误返回：结构化 JSON 原文
    if "error" in result:
        return json.dumps(result, ensure_ascii=False)

    if skill_name in _SUMMARIZER_NAMES:
        summary = result.get("summary", "") or ""
        filename = result.get("filename", "") or ""
        return f"[文件: {filename}]\n{summary}" if filename else summary

    if skill_name in {"video_summarizer", "video_summarizer_baidu"}:
        title = result.get("title", "") or ""
        summary = result.get("summary", "") or ""
        artifacts = result.get("artifacts") or {}
        lines: list[str] = []
        lines.append(f"[视频: {title}]" if title else "[视频]")
        if summary:
            lines.append(summary)
        link_lines: list[str] = []
        label_map = {"video": "视频", "audio": "音频", "subtitle": "字幕"}
        for key, label in label_map.items():
            info = artifacts.get(key)
            if not info:
                continue
            url = info.get("url") if isinstance(info, dict) else None
            if url:
                link_lines.append(f"- {label}: {url}")
        if link_lines:
            lines.append("")
            lines.append("素材链接：")
            lines.extend(link_lines)
        return "\n".join(lines)

    # 未识别的 skill：回退为字符串
    return str(result)
