import logging
import json
import re
from typing import Literal, AsyncGenerator

from langchain_core.messages import AIMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from openai import AsyncOpenAI

from app.agents.core.json_utils import LLMJSONError, parse_llm_json
from app.agents.core.intent import find_missing_fields
from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.openai_client import create_openai_client
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.core.state import SystemState
from app.agents.debug.prompt_debug import render_agent_prompt
from app.agents.memory.memory_formatter import format_memory_context
from app.config import settings

logger = logging.getLogger(__name__)

# 合法路由节点
VALID_ROUTES = {"interviewer", "architect", "generate", "finish"}

FORMAT_INSTRUCTIONS = """
输出要求：
JSON结构必须严格如下：
{
  "next_node": "interviewer/architect/generate/finish 选一个"
}
"""

def _create_native_openai_client(state: dict, role: str) -> AsyncOpenAI:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    
    api_key = llm_config.get("api_key", settings.LLM_API_KEY)
    base_url = llm_config.get("base_url", settings.LLM_BASE_URL)
    
    return create_openai_client(
        api_key=api_key,
        base_url=base_url,
    )

def _get_model_name(state: dict, role: str) -> str:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    return llm_config.get("model", settings.LLM_MODEL)

async def _repair_supervisor_json(
    llm,
    raw_output: str,
    current_input: str,
    has_blueprint: bool,
    intent_complete: bool,
) -> dict:
    """修复格式错误的JSON"""
    repair_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("supervisor.repair_json")),
            (
                "user",
                "格式要求：\n{format_instructions}\n\n"
                "当前用户输入：{current_input}\n"
                "是否已有蓝图：{has_blueprint}\n"
                "需求是否完整：{intent_complete}\n"
                "错误原始内容：{raw_output}\n"
                "请修复并只返回正确的JSON。"
            ),
        ]
    )
    repair_chain = repair_prompt | llm | StrOutputParser()
    repaired_str = await repair_chain.ainvoke(
        {
            "current_input": current_input,
            "has_blueprint": has_blueprint,
            "intent_complete": intent_complete,
            "raw_output": raw_output,
            "format_instructions": FORMAT_INSTRUCTIONS,
        }
    )

    try:
        repaired = json.loads(repaired_str.strip())
        if repaired.get("next_node") not in VALID_ROUTES:
            repaired["next_node"] = "interviewer"
        logger.info("路由JSON修复成功 | 修复结果：%s", repaired.get("next_node"))
        return repaired
    except:
        logger.error("JSON修复失败，使用默认路由")
        return {"next_node": "interviewer"}

async def supervisor_node(state: SystemState) -> dict:
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    file_ids = state.get("file_ids", []) or []
    blueprint = state.get("blueprint", {}) or {}
    teacher_intent = state.get("teacher_intent", {}) or {}
    memory_context = state.get("memory_context")
    memory_context_str = format_memory_context(memory_context)

    if file_ids:
        logger.info("检测到文件上传，路由至：interviewer")
        return {
            "next_route": "interviewer",
            "current_stage": "clarifying",
            "route_reason": "当前轮次包含上传文件，需先处理资料",
            "plan_steps": [
                "读取新上传的资料",
                "回答问题或澄清不完整的需求",
                "判断是否可以进入蓝图设计"
            ],
            "next_best_action": "先读取当前上传资料，再决定继续澄清或进入蓝图设计。",
            "user_confirmation_required": False,
        }

    client = _create_native_openai_client(state, "supervisor")
    model_name = _get_model_name(state, "supervisor")
    has_blueprint = bool(blueprint)
    intent_complete = bool(teacher_intent.get("is_complete"))

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("supervisor.system")),
            ("placeholder", "{messages}"),
            (
                "user",
                "格式要求：\n{format_instructions}\n\n"
                "当前用户输入：{current_input}\n"
                "是否已有蓝图：{has_blueprint}\n"
                "需求是否完整：{intent_complete}\n"
            ),
        ]
    )

    formatted_messages = prompt.format_messages(
        messages=messages,
        current_input=current_input,
        has_blueprint=has_blueprint,
        intent_complete=intent_complete,
        memory_context=memory_context_str,
        format_instructions=FORMAT_INSTRUCTIONS,
    )
    render_agent_prompt("supervisor", formatted_messages)

    openai_messages = []
    for m in formatted_messages:
        role = "user" if m.type == "human" else "assistant"
        if m.type == "system":
            role = "system"
        openai_messages.append({"role": role, "content": m.content})

    try:
        completion = await client.chat.completions.create(
            model=model_name,
            messages=openai_messages,
            stream=True,
        )

        full_content = ""

        async for chunk in completion:
            delta = chunk.choices[0].delta
            if hasattr(delta, 'content') and delta.content:
                full_content += delta.content

        logger.info("调度器原始返回：%s", str(full_content)[:400])

    except Exception as e:
        logger.error("原生 OpenAI 调用失败：%s，尝试使用 LangChain 回退", e)
        llm = create_agent_llm(state, "supervisor")
        chain = prompt | llm | StrOutputParser()
        full_content = await chain.ainvoke({
            "messages": messages,
            "current_input": current_input,
            "has_blueprint": has_blueprint,
            "intent_complete": intent_complete,
            "memory_context": memory_context_str,
            "format_instructions": FORMAT_INSTRUCTIONS,
        })
        logger.info("调度器原始返回（回退）：%s", str(full_content)[:400])

    def extract_json_from_output(text: str) -> dict | None:
        text = text.strip()
        try:
            return json.loads(text)
        except:
            pass
        
        json_match = re.search(r'\{[\s\S]*\}', text)
        if json_match:
            try:
                return json.loads(json_match.group())
            except:
                pass
        
        code_block_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
        if code_block_match:
            try:
                return json.loads(code_block_match.group(1).strip())
            except:
                pass
        
        # 最后再尝试修复（字符串内未转义的引号等）
        try:
            return parse_llm_json(text)
        except LLMJSONError:
            return None

    result = extract_json_from_output(full_content)
    
    if result is None:
        logger.warning("JSON解析失败，尝试修复")
        llm = create_agent_llm(state, "supervisor")
        result = await _repair_supervisor_json(
            llm=llm,
            raw_output=str(full_content),
            current_input=current_input,
            has_blueprint=has_blueprint,
            intent_complete=intent_complete,
        )
    
    if result.get("next_node") not in VALID_ROUTES:
        result["next_node"] = "interviewer"

    # Architect 以完整意图为输入；必填要素未齐时先由 Interviewer 抽取并追问
    if result["next_node"] == "architect" and find_missing_fields(teacher_intent):
        result["next_node"] = "interviewer"

    route = result["next_node"]
    stage = {
        "interviewer": "clarifying",
        "architect": "designing",
        "generate": "generating",
        "finish": state.get("current_stage", "clarifying")
    }.get(route, "clarifying")

    next_best_action = {
        "interviewer": "继续澄清需求或回答资料相关问题。",
        "architect": "整理教学蓝图与内容结构。",
        "generate": "请点击右侧面板的【前往生成】按钮进入生成页。",
        "finish": "等待老师下一步指令。",
    }.get(route, "")

    plan_steps = {
        "interviewer": ["补齐缺失信息", "结合资料回答问题", "判断是否进入设计"],
        "architect": ["整理目标与约束", "设计蓝图", "等待老师确认"],
        "generate": ["读取蓝图", "执行产物生成", "返回结果摘要"],
        "finish": ["等待下一轮输入"],
    }.get(route, [])

    logger.info("最终路由：%s", route)

    update: dict = {
        "next_route": route,
        "current_stage": stage,
        "route_reason": "",
        "plan_steps": plan_steps,
        "next_best_action": next_best_action,
        "user_confirmation_required": route == "generate",
    }

    if route == "generate":
        update["messages"] = [
            AIMessage(
                content=(
                    "蓝图已确认，可以开始生成课件。\n"
                    "请点击右侧面板中的【前往生成】按钮进入生成页，"
                    "在那里可以选择需要生成的产物（PPT / 教案 / 互动游戏）与高级参数，"
                    "生成结果会进入课件列表并支持后续预览、下载与修改。"
                )
            )
        ]

    return update
