"""审查智能体。

- review_deck_content：Agent PPT 引擎使用，对照教学需求与蓝图审查实际构建出的每页内容；
- review_js_code：Codex 引擎使用，审查 Codex 生成的 pptxgenjs 脚本。
"""
import json
import logging
from typing import List

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.agents.core.json_utils import parse_llm_json
from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section

logger = logging.getLogger(__name__)


class ReviewResult(BaseModel):
    """审查结果"""
    passed: bool = Field(description="是否通过审查")
    issues: List[str] = Field(default_factory=list, description="需要修改的问题清单")
    suggestions: str = Field(default="", description="修改建议摘要，供下一轮修改参考")
    skipped: bool = Field(default=False, description="审查服务异常，本次审查未执行完成")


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
    """审查课件内容，服务异常时明确记录审查被跳过。"""
    from app.agents.services.llm_service import supports_json_mode

    try:
        llm = create_agent_llm({"llm_configs": llm_configs or {}}, "reviewer")
        if supports_json_mode(getattr(llm, "model_name", "")):
            llm = llm.bind(response_format={"type": "json_object"})
        prompt = load_prompt_section("reviewer.ppt_deck").format(
            intent_json=json.dumps(intent_dict, ensure_ascii=False),
            blueprint_json=json.dumps(blueprint or {}, ensure_ascii=False),
            deck_outline=format_deck_outline(slides),
        )
        response = await llm.ainvoke([("system", prompt), ("user", "请审查以上课件内容。")])
        result = ReviewResult.model_validate(parse_llm_json(response.content))
        result.skipped = False
        logger.info("ReviewAgent result: passed=%s, issues=%d", result.passed, len(result.issues))
        return result
    except Exception as exc:
        logger.warning("ReviewAgent 调用失败，跳过内容审查: %s", exc)
        return ReviewResult(
            passed=False, skipped=True,
            issues=["内容审查服务暂不可用，请人工核对课件内容"],
        )


async def review_js_code(
    js_code: str,
    intent_dict: dict,
    blueprint: dict,
    js_filename: str = "",
    llm_configs: dict | None = None,
) -> ReviewResult:
    """审查 Codex 生成的 pptxgenjs 脚本，返回 ReviewResult。

    Args:
        js_code: 待审查的 JS 源代码字符串
        intent_dict: 教学意图字典
        blueprint: 教学蓝图字典
        llm_configs: 可选的 LLM 配置（来自 SystemState）
    """
    parser = PydanticOutputParser(pydantic_object=ReviewResult)

    # 构建一个精简的 state 用于 create_agent_llm
    mini_state = {"llm_configs": llm_configs or {}}
    llm = create_agent_llm(mini_state, "reviewer")

    prompt = ChatPromptTemplate.from_messages([
        ("system", load_prompt_section("reviewer.ppt_js")),
        ("user", "请开始审查以上 JS 代码。"),
    ])

    chain = prompt | llm | parser

    try:
        result = await chain.ainvoke({
            "blueprint_json": json.dumps(blueprint, ensure_ascii=False),
            "intent_json": json.dumps(intent_dict, ensure_ascii=False),
            "js_code": js_code,
            "js_filename": js_filename,
            "format_instructions": parser.get_format_instructions(),
        })
        logger.info(
            "ReviewAgent result: passed=%s, issues_count=%d",
            result.passed,
            len(result.issues),
        )
        return result
    except Exception as exc:
        logger.warning("ReviewAgent 调用失败，标记为未通过以触发降级: %s", exc, exc_info=True)
        return ReviewResult(
            passed=False,
            issues=["审查服务异常，请人工检查生成的代码"],
            suggestions=f"审查服务错误: {exc}",
        )
