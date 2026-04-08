"""Word 文档摘要技能"""

from __future__ import annotations

import logging
from typing import Any, Dict

from app.agents.skills.base import SkillBase
from app.agents.skills.llm_utils import (
    extract_relevant_text,
    summarize_with_llm,
)

logger = logging.getLogger(__name__)


class WordSummarizerSkill(SkillBase):
    """总结 Word 文档内容，支持全文摘要和关键词聚焦摘要。"""

    @property
    def name(self) -> str:
        return "word_summarizer"

    @property
    def description(self) -> str:
        return "总结 Word 文档的主要内容，支持全文摘要和关键词聚焦摘要"

    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """
        参数 (通过 kwargs 传入):
            text: str — 已提取的 Word 文本（来自 extracted_content）
            keyword: str | None — 可选关键词，聚焦摘要
            llm_config: dict | None — LLM 配置
        """
        text = kwargs.get("text", "")
        keyword = kwargs.get("keyword", "")
        llm_config = kwargs.get("llm_config")

        if not text.strip():
            return {"summary": "Word 文档内容为空，无法生成摘要。"}

        try:
            if keyword:
                relevant = extract_relevant_text(text, [keyword])
                if not relevant:
                    return {"summary": f"未在文档中找到与{keyword}相关的内容。"}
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
            return {"summary": summary}
        except Exception as exc:
            logger.error("Word 摘要生成失败: %s", exc, exc_info=True)
            return {"summary": f"Word 摘要生成失败：{exc}"}
