"""Word 文档摘要技能"""

from __future__ import annotations

import logging
from typing import Any, Dict

from app.agents.skills.base import SkillBase
from app.agents.skills._file_resolver import resolve_target_file_text
from app.agents.skills.llm_utils import (
    extract_relevant_text,
    summarize_with_llm,
)
from app.entity.schemas import FileType

logger = logging.getLogger(__name__)


class WordSummarizerSkill(SkillBase):
    """总结 Word 文档内容，支持全文摘要和关键词聚焦摘要。"""

    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        text = kwargs.get("text", "") or ""
        filename = kwargs.get("filename", "") or ""
        keyword = kwargs.get("keyword", "") or ""
        llm_config = kwargs.get("llm_config") or kwargs.get("_llm_config")

        if not text.strip():
            text, filename = await resolve_target_file_text(
                query=kwargs.get("query", "") or "",
                session_id=kwargs.get("_session_id"),
                file_ids=kwargs.get("_file_ids"),
                expected_type=FileType.WORD,
            )

        if not text.strip():
            return {"summary": "Word 文档内容为空，无法生成摘要。", "filename": filename}

        try:
            if keyword:
                relevant = extract_relevant_text(text, [keyword])
                if not relevant:
                    return {
                        "summary": f"未在文档中找到与{keyword}相关的内容。",
                        "filename": filename,
                    }
                summary = await summarize_with_llm(
                    relevant,
                    f"请围绕关键词{keyword}对这份 Word 文档进行摘要",
                    llm_config,
                )
            else:
                summary = await summarize_with_llm(
                    text,
                    "请总结这份 Word 文档的主要内容",
                    llm_config,
                )
            return {"summary": summary, "filename": filename}
        except Exception as exc:
            logger.error("Word 摘要生成失败: %s", exc, exc_info=True)
            return {"summary": f"Word 摘要生成失败：{exc}", "filename": filename}
