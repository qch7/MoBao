"""课件内容审查智能体 — 对照教学需求与蓝图，审查 Agent PPT 引擎实际构建出的每页内容。"""
import json
import logging
from typing import List

from pydantic import BaseModel, Field

from app.agents.core.json_utils import parse_llm_json
from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section

logger = logging.getLogger(__name__)


class ReviewResult(BaseModel):
    """审查结果"""
    passed: bool = Field(description="是否通过审查")
    issues: List[str] = Field(default_factory=list, description="需要修改的问题清单")


def format_deck_outline(slides: list[dict]) -> str:
    """把构建报告里每页的标题和文字整理成审查用的大纲。"""
    blocks = []
    for slide in slides:
        lines = [f"第 {slide.get('index')} 页：{slide.get('title') or '（无标题）'}"]
        lines += [f"  - {text}" for text in (slide.get("text") or [])[:15]]
        blocks.append("\n".join(lines))
    return "\n".join(blocks)


async def review_deck_content(
    slides: list[dict],
    intent_dict: dict,
    blueprint: dict,
    llm_configs: dict | None = None,
) -> ReviewResult:
    """审查课件内容。审查服务本身出错时视为通过（不让审查故障阻塞生成）。"""
    from app.agents.services.llm_service import supports_json_mode

    llm = create_agent_llm({"llm_configs": llm_configs or {}}, "reviewer")
    if supports_json_mode(getattr(llm, "model_name", "")):
        llm = llm.bind(response_format={"type": "json_object"})

    prompt = load_prompt_section("reviewer.ppt_deck").format(
        intent_json=json.dumps(intent_dict, ensure_ascii=False),
        blueprint_json=json.dumps(blueprint or {}, ensure_ascii=False),
        deck_outline=format_deck_outline(slides),
    )
    try:
        response = await llm.ainvoke([("system", prompt), ("user", "请审查以上课件内容。")])
        result = ReviewResult.model_validate(parse_llm_json(response.content))
        logger.info("ReviewAgent result: passed=%s, issues=%d", result.passed, len(result.issues))
        return result
    except Exception as exc:
        logger.warning("ReviewAgent 调用失败，跳过内容审查: %s", exc)
        return ReviewResult(passed=True, issues=[])
