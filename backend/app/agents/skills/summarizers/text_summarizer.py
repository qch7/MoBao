"""纯文本摘要技能"""

from __future__ import annotations

import logging
from typing import Any, Dict

from app.agents.skills.base import SkillBase
from app.agents.skills.llm_utils import (
    extract_relevant_text,
    summarize_with_llm,
)

logger = logging.getLogger(__name__)


class TextSummarizerSkill(SkillBase):
    """总结纯文本内容，支持 LLM 摘要和关键词聚焦摘要。"""

    @property
    def name(self) -> str:
        return "text_summarizer"

    @property
    def description(self) -> str:
        return "总结纯文本内容，支持全文摘要和关键词聚焦摘要"

    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """
        参数 (通过 kwargs 传入):
            text: str — 纯文本内容（来自 extracted_content）
            keyword: str | None — 可选关键词，聚焦摘要
            llm_config: dict | None — LLM 配置
        """
        text = kwargs.get("text", "")
        keyword = kwargs.get("keyword", "")
        llm_config = kwargs.get("llm_config")

        if not text.strip():
            return {"summary": "文本内容为空，无法生成摘要。"}

        try:
            if keyword:
                relevant = extract_relevant_text(text, [keyword])
                if not relevant:
                    return {"summary": f"未在文本中找到与{keyword}相关的内容。"}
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
            return {"summary": summary}
        except Exception as exc:
            logger.error("文本摘要生成失败: %s", exc, exc_info=True)
            return {"summary": f"文本摘要生成失败：{exc}"}
