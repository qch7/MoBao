import logging
from typing import Literal

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.agents.state import SystemState

logger = logging.getLogger(__name__)


class RouteResponse(BaseModel):
    next_node: Literal["interviewer", "architect", "generate", "finish"] = Field(
        description="The next node to execute."
    )
    reasoning: str = Field(description="Why this route is chosen.")


async def supervisor_node(state: SystemState) -> dict:
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    file_ids = state.get("file_ids", []) or []
    blueprint = state.get("blueprint", {}) or {}
    teacher_intent = state.get("teacher_intent", {}) or {}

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
            "next_best_action": "先读取当前上传材料，再决定是否继续澄清或进入蓝图设计。",
            "user_confirmation_required": False,
        }

    parser = PydanticOutputParser(pydantic_object=RouteResponse)

    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get("supervisor") or llm_configs.get("default") or {}
    from app.config import settings

    llm = ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """You are the orchestration supervisor for a teaching-design agent.

Available routes:
- interviewer: clarify the teacher's request, answer questions, or use tools to inspect uploaded material
- architect: design or revise a teaching blueprint
- generate: generate outputs after the blueprint is confirmed
- finish: stop and wait

Rules:
1. If user intent is incomplete or they are asking questions, use interviewer.
2. If the request is to design or revise a plan/blueprint, use architect.
3. If a blueprint already exists and the user confirms to proceed, use generate.
4. Otherwise finish.

Return strict JSON only.
{format_instructions}
""",
            ),
            ("placeholder", "{messages}"),
            (
                "user",
                "current_input={current_input}\n"
                "has_blueprint={has_blueprint}\n"
                "intent_complete={intent_complete}\n",
            ),
        ]
    )

    chain = prompt | llm | parser
    result = await chain.ainvoke(
        {
            "messages": messages,
            "current_input": current_input,
            "has_blueprint": bool(blueprint),
            "intent_complete": bool(teacher_intent.get("is_complete")),
            "format_instructions": parser.get_format_instructions(),
        }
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
        "generate": "开始生成课件产物。",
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
