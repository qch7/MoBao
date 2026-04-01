import logging
from typing import Literal

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.core.state import SystemState
from app.agents.debug.prompt_debug import render_agent_prompt
from app.agents.memory.memory_formatter import format_memory_context

logger = logging.getLogger(__name__)


class RouteResponse(BaseModel):
    next_node: Literal["interviewer", "architect", "generate", "finish"] = Field(
        description="The next node to execute."
    )
    reasoning: str = Field(description="Why this route is chosen.")


async def _repair_supervisor_json(
    llm,
    raw_output: str,
    current_input: str,
    has_blueprint: bool,
    intent_complete: bool,
) -> RouteResponse:
    parser = PydanticOutputParser(pydantic_object=RouteResponse)
    repair_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("supervisor.repair_json")),
            (
                "user",
                "current_input={current_input}\n"
                "has_blueprint={has_blueprint}\n"
                "intent_complete={intent_complete}\n"
                "raw_output={raw_output}",
            ),
        ]
    )
    repair_chain = repair_prompt | llm | parser
    repaired = await repair_chain.ainvoke(
        {
            "current_input": current_input,
            "has_blueprint": has_blueprint,
            "intent_complete": intent_complete,
            "raw_output": raw_output,
            "format_instructions": parser.get_format_instructions(),
        }
    )
    logger.info(
        "Supervisor JSON repaired successfully | raw_preview=%s | repaired_route=%s",
        raw_output[:200],
        repaired.next_node,
    )
    return repaired


async def supervisor_node(state: SystemState) -> dict:
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    file_ids = state.get("file_ids", []) or []
    blueprint = state.get("blueprint", {}) or {}
    teacher_intent = state.get("teacher_intent", {}) or {}
    memory_context = state.get("memory_context")
    
    memory_context_str = format_memory_context(memory_context)

    if file_ids:
        logger.info(
            "Supervisor routing decision: interviewer (current turn has %s file attachments; file tool will handle them)",
            len(file_ids),
        )
        return {
            "next_route": "interviewer",
            "current_stage": "clarifying",
            "route_reason": "Current turn includes uploaded files; interviewer should decide whether to inspect them.",
            "plan_steps": [
                "Read the newly uploaded material",
                "Answer the user's question or clarify missing teaching intent",
                "Decide whether we can move to blueprint design",
            ],
            "next_best_action": "先读取当前上传材料，再决定是继续澄清还是进入蓝图设计。",
            "user_confirmation_required": False,
        }

    parser = PydanticOutputParser(pydantic_object=RouteResponse)
    llm = create_agent_llm(state, "supervisor")

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("supervisor.system")),
            ("placeholder", "{messages}"),
            (
                "user",
                "current_input={current_input}\n"
                "has_blueprint={has_blueprint}\n"
                "intent_complete={intent_complete}\n",
            ),
        ]
    )

    has_blueprint = bool(blueprint)
    intent_complete = bool(teacher_intent.get("is_complete"))

    formatted_messages = prompt.format_messages(
        messages=messages,
        current_input=current_input,
        has_blueprint=has_blueprint,
        intent_complete=intent_complete,
        memory_context=memory_context_str,
        format_instructions=parser.get_format_instructions(),
    )
    render_agent_prompt("supervisor", formatted_messages)

    chain = prompt | llm
    raw_response = await chain.ainvoke(
        {
            "messages": messages,
            "current_input": current_input,
            "has_blueprint": has_blueprint,
            "intent_complete": intent_complete,
            "memory_context": memory_context_str,
            "format_instructions": parser.get_format_instructions(),
        }
    )
    raw_output = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
    logger.info("Supervisor raw output received | preview=%s", str(raw_output)[:400])

    try:
        result = parser.parse(raw_output)
    except Exception as parse_exc:
        logger.warning(
            "Supervisor output parsing failed, attempting repair | error=%s | raw_preview=%s",
            parse_exc,
            str(raw_output)[:400],
        )
        result = await _repair_supervisor_json(
            llm=llm,
            raw_output=str(raw_output),
            current_input=current_input,
            has_blueprint=has_blueprint,
            intent_complete=intent_complete,
        )

    route = result.next_node
    stage = {
        "interviewer": "clarifying",
        "architect": "designing",
        "generate": "generating",
        "finish": state.get("current_stage", "clarifying") or "clarifying",
    }.get(route, "clarifying")
    next_best_action = {
        "interviewer": "继续澄清需求或回答资料相关问题。",
        "architect": "整理教学蓝图与内容结构。",
        # "generate": "开始生成课件产物。",
        "finish": "等待老师下一步指令。",
    }.get(route, "")
    plan_steps = {
        "interviewer": ["补齐缺失信息", "结合资料回答问题", "判断是否进入设计"],
        "architect": ["整理目标与约束", "设计蓝图", "等待老师确认"],
        "generate": ["读取蓝图", "执行产物生成", "返回结果摘要"],
        "finish": ["等待下一轮输入"],
    }.get(route, ["等待下一轮输入"])

    logger.info(
        "Supervisor routing decision: %s (reasoning: %s)",
        route,
        result.reasoning,
    )
    return {
        "next_route": route,
        "current_stage": stage,
        "route_reason": result.reasoning,
        "plan_steps": plan_steps,
        "next_best_action": next_best_action,
        "user_confirmation_required": route == "generate",
    }
