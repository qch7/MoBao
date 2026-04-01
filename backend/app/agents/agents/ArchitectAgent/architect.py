import json
import logging
from typing import List

from langchain_core.messages import AIMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section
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


async def architect_node(state: SystemState) -> dict:
    """
    大纲/指令集设计 Agent：融合意图与素材，输出 Blueprint，供下游生成器使用
    """

    intent = state.get("teacher_intent", {})
    rag_context = state.get("rag_context", "")
    memory_context = state.get("memory_context")
    
    memory_context_str = format_memory_context(memory_context)

    parser = PydanticOutputParser(pydantic_object=ArchitectOutput)
    llm = create_agent_llm(state, "architect")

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
        response_model = parser.parse(raw_output)

        blueprint_data = response_model.model_dump()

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
