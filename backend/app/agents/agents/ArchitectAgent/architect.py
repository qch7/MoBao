import json
import logging
from typing import Any, List

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field, ValidationError

from app.agents.core.json_utils import LLMJSONError, parse_llm_json
from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section
from app.config import settings
from app.entity import TeachingIntent
from app.agents.core.state import SystemState
from app.agents.debug.prompt_debug import render_agent_prompt
from app.agents.memory.memory_formatter import format_memory_context

logger = logging.getLogger(__name__)


class SlideBlueprint(BaseModel):
    """单页大纲设计"""

    page_title: str = Field(description="页面/环节 标题")
    points: List[str] = Field(description="核心知识点或活动说明")
    media_requirements: str = Field(default="", description="媒体要求，如：插图、视频、互动组件等")


class ArchitectOutput(BaseModel):
    """课件架构师输出的大纲总蓝图"""

    title: str = Field(description="课件标题")
    structure: List[SlideBlueprint] = Field(description="页面结构数组")
    requirements: str = Field(description="全局特殊要求或备注")
    intent_updates: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "老师在最近对话中修改过、与【教师教学意图】不一致的字段及其新值，字段名和类型沿用意图 JSON"
            "（例如 {\"duration\": \"40分钟\"}）；additional_notes 等字段里的旧说法也要一并改掉。"
            "只写老师明确要求修改的内容，没有则为空对象"
        ),
    )


def _merge_intent(intent: dict, updates: dict) -> dict:
    """把老师在蓝图阶段提出的修改写回教学意图，避免下游同时拿到互相矛盾的意图和蓝图。"""
    merged = dict(intent)
    for key, value in updates.items():
        if key == "is_complete" or key not in TeachingIntent.model_fields or not value:
            continue
        try:
            TeachingIntent(**{key: value})
        except ValidationError:
            logger.warning("忽略类型不符的意图修改 | field=%s", key)
            continue
        merged[key] = value
    return merged


def _parse_blueprint(raw_output: str) -> ArchitectOutput:
    """解析蓝图：容忍代码块包裹、字符串内未转义引号等常见格式问题。"""
    try:
        return ArchitectOutput.model_validate(parse_llm_json(raw_output))
    except ValidationError as exc:
        raise LLMJSONError(f"蓝图字段不符合要求：{exc.errors()[:3]}") from exc


def _architect_llm(state: SystemState):
    """蓝图很长：放宽输出上限；模型支持时开启 JSON 模式，从源头保证输出是合法 JSON。"""
    from app.agents.services.llm_service import supports_json_mode

    llm = create_agent_llm(state, "architect")
    bind_kwargs = {"max_tokens": settings.LLM_MAX_TOKENS}
    if supports_json_mode(getattr(llm, "model_name", "")):
        bind_kwargs["response_format"] = {"type": "json_object"}
    return llm.bind(**bind_kwargs)


async def architect_node(state: SystemState) -> dict:
    """
    大纲/指令集设计 Agent：融合意图与素材，输出 Blueprint，供下游生成器使用
    """

    intent = state.get("teacher_intent", {})
    rag_context = state.get("rag_context", "")
    memory_context = state.get("memory_context")
    
    memory_context_str = format_memory_context(memory_context)

    parser = PydanticOutputParser(pydantic_object=ArchitectOutput)
    llm = _architect_llm(state)

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("architect.system")),
            ("user", "请开始设计教学蓝图。"),
        ]
    )

    try:
        formatted_messages = prompt.format_messages(
            intent=json.dumps(intent, ensure_ascii=False),
            rag_context=rag_context,
            memory_context=memory_context_str,
            format_instructions=parser.get_format_instructions(),
        )
        render_agent_prompt("architect", formatted_messages)

        chain = prompt | llm
        raw_response = await chain.ainvoke(
            {
                "intent": json.dumps(intent, ensure_ascii=False),
                "rag_context": rag_context,
                "memory_context": memory_context_str,
                "format_instructions": parser.get_format_instructions(),
            }
        )
        raw_output = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
        logger.info("Architect raw output received | preview=%s", raw_output[:400])
        try:
            response_model = _parse_blueprint(raw_output)
        except LLMJSONError as parse_err:
            # 本地修复也不行时，把错误反馈给模型重写一次
            logger.warning("Architect 输出无法解析，要求模型修正后重试: %s", parse_err)
            retry_response = await llm.ainvoke(
                formatted_messages
                + [
                    AIMessage(content=raw_output),
                    HumanMessage(
                        content=(
                            f"上面的输出不是合法的蓝图 JSON（{parse_err}）。请重新输出完整、合法的 JSON，"
                            "不要包含任何其他文字；字符串内部如需引号请使用中文引号「」。"
                        )
                    ),
                ]
            )
            raw_output = retry_response.content if hasattr(retry_response, "content") else str(retry_response)
            response_model = _parse_blueprint(raw_output)

        blueprint_data = response_model.model_dump(exclude={"intent_updates"})

        title = blueprint_data.get("title", "未命名大纲")
        structure = blueprint_data.get("structure", [])
        requirements = blueprint_data.get("requirements", "")

        md_content = f"### 教学蓝图《{title}》设计完成（共 {len(structure)} 个环节）\n\n"

        for index, slide in enumerate(structure, 1):
            md_content += f"**{index}. {slide.get('page_title', '新建页面')}**\n"
            for point in slide.get("points", []):
                md_content += f"- {point}\n"
            if slide.get("media_requirements"):
                md_content += f"- *媒体要求*: {slide.get('media_requirements')}\n"
            md_content += "\n"

        if requirements:
            md_content += f"**全局要求/备注**：\n{requirements}\n\n"

        md_content += (
            "---\n"
            "请您审阅大纲：\n"
            "- 如果确认无误，请回复\u201c开始生成\u201d或点击生成按钮。\n"
            "- 如果有修改意见，请直接告诉我需要调整的部分。"
        )

        return {
            "blueprint": blueprint_data,
            "teacher_intent": _merge_intent(intent, response_model.intent_updates),
            "messages": [AIMessage(content=md_content)],
            "current_stage": "designing",
            "plan_steps": ["整理需求", "产出教学蓝图", "等待老师确认"],
            "next_best_action": "请老师确认蓝图，确认后即可进入生成。",
            "user_confirmation_required": True,
        }
    except Exception as exc:
        logger.error("Architect node failed: %s", exc, exc_info=True)
        return {
            "blueprint": {},
            "error_occurred": True,
            "messages": [AIMessage(content="抱歉，课件大纲设计时遇到了问题，请稍后重试。")],
        }
