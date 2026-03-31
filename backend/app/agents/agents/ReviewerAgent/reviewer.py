"""PPT JS 代码审查智能体 — 审查 Codex 生成的 pptxgenjs 脚本"""
import json
import logging
from typing import List

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section

logger = logging.getLogger(__name__)


class ReviewResult(BaseModel):
    """审查结果"""
    passed: bool = Field(description="JS 代码是否通过审查，True 表示通过")
    issues: List[str] = Field(default_factory=list, description="发现的问题清单")
    suggestions: str = Field(default="", description="修改建议摘要，供下一轮 Codex 参考")


async def review_js_code(
    js_code: str,
    intent_dict: dict,
    blueprint: dict,
    js_filename: str = "",
    llm_configs: dict | None = None,
) -> ReviewResult:
    """审查 Codex 生成的 JS 代码，返回 ReviewResult。

    Args:
        js_code: 待审查的 JS 源代码字符串
        intent_dict: 教学意图字典
        blueprint: 教学蓝图字典
        llm_configs: 可选的 LLM 配置（来自 SystemState）
    """
    parser = PydanticOutputParser(pydantic_object=ReviewResult)

    # 构建一个精简的 state 用于 create_agent_llm
    mini_state = {"llm_configs": llm_configs or {}}
    llm = create_agent_llm(mini_state, "reviewer", streaming=True)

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
