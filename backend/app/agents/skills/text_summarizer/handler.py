"""纯文本摘要技能"""

from __future__ import annotations

import logging
from typing import Any, Dict

from app.agents.skills.base import SkillBase
from app.agents.skills._file_resolver import resolve_target_file_text
from app.agents.skills.llm_utils import (
    extract_relevant_text,
    summarize_with_llm,
)

logger = logging.getLogger(__name__)


class TextSummarizerSkill(SkillBase):
    """总结纯文本内容，支持 LLM 摘要和关键词聚焦摘要。"""

    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        text = kwargs.get("text", "") or ""
        filename = kwargs.get("filename", "") or ""
        keyword = kwargs.get("keyword", "") or ""
        llm_config = kwargs.get("llm_config") or kwargs.get("_llm_config")

        if not text.strip():
            # 不限定 expected_type：text_summarizer 同时作为兜底 skill
            text, filename = await resolve_target_file_text(
                query=kwargs.get("query", "") or "",
                session_id=kwargs.get("_session_id"),
                file_ids=kwargs.get("_file_ids"),
            )

        if not text.strip():
            return {"summary": "文本内容为空，无法生成摘要。", "filename": filename}

        try:
            if keyword:
                relevant = extract_relevant_text(text, [keyword])
                if not relevant:
                    return {
                        "summary": f"未在文本中找到与{keyword}相关的内容。",
                        "filename": filename,
                    }
                summary = await summarize_with_llm(
                    relevant,
                    f"请围绕关键词{keyword}对这段文本进行摘要",
                    llm_config,
                )
            else:
                summary = await summarize_with_llm(
                    text,
                    "请对这段纯文本内容进行详细摘要",
                    llm_config,
                )
            return {"summary": summary, "filename": filename}
        except Exception as exc:
            logger.error("文本摘要生成失败: %s", exc, exc_info=True)
            return {"summary": f"文本摘要生成失败：{exc}", "filename": filename}
