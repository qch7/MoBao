import json
import logging
import re
from typing import Optional, Any

from langchain_core.messages import AIMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.callbacks.manager import adispatch_custom_event
from langchain_core.runnables import RunnableConfig
from openai import AsyncOpenAI

from app.agents.core.json_utils import LLMJSONError, parse_llm_json
from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.openai_client import create_openai_client
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.core.state import SystemState
from app.agents.debug.prompt_debug import render_agent_prompt
from .tool.interviewer_tools import collect_interviewer_tool_context
from app.agents.memory.memory_formatter import format_memory_context
from app.config import settings

logger = logging.getLogger(__name__)

REQUIRED_INTENT_FIELDS = {
    "subject": "学科",
    "topic": "主题",
    "grade_level": "学段",
    "duration": "课时",
    "teaching_goals": "教学目标",
    "knowledge_points": "知识点",
}

# 格式指令（全中文）
FORMAT_INSTRUCTIONS = """
输出要求：
严格按以下结构输出：
{
  "reply_to_user": "对老师的回复",
  "updated_intent": {
    "subject": "学科",
    "topic": "主题",
    "grade_level": "学段",
    "duration": "课时",
    "teaching_goals": [],
    "knowledge_points": [],
    "is_complete": true/false
  }
}
"""

def _find_missing_fields(intent: dict) -> list[str]:
    missing_fields: list[str] = []
    for key, label in REQUIRED_INTENT_FIELDS.items():
        value = intent.get(key)
        if isinstance(value, list):
            if not value:
                missing_fields.append(label)
            continue
        if not value:
            missing_fields.append(label)
    return missing_fields

def _create_native_openai_client(state: dict, role: str) -> AsyncOpenAI:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    return create_openai_client(
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
    )


def _get_model_name(state: dict, role: str) -> str:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    return llm_config.get("model", settings.LLM_MODEL)


def _normalize_openai_delta_text(value: Any) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("content") or ""))
            else:
                parts.append(str(getattr(item, "text", "") or getattr(item, "content", "") or ""))
        return "".join(parts)
    return str(value)


async def interviewer_node(state: SystemState, config: RunnableConfig | None = None) -> dict:
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    current_intent = state.get("teacher_intent", {})
    rag_context = state.get("rag_context", "")
    session_id = state.get("session_id", "")
    file_ids = state.get("file_ids", []) or []
    llm_configs = state.get("llm_configs", {}) or {}
    memory_context = state.get("memory_context")
    memory_context_str = format_memory_context(memory_context)

    logger.info(
        f"Interviewer 开始 | 年级={current_intent.get('grade_level')} | "
        f"学科={current_intent.get('subject')} | 主题={current_intent.get('topic')}"
    )

    llm = create_agent_llm(state, "interviewer")
    client = _create_native_openai_client(state, "interviewer")
    model_name = _get_model_name(state, "interviewer")

    # 工具上下文获取
    tool_context = ""
    display_summary = ""
    tool_sources: list[str] = []
    try:
        tool_context, display_summary, tool_sources = await collect_interviewer_tool_context(
            llm=llm,
            messages=messages,
            current_input=current_input,
            current_intent=current_intent,
            session_id=session_id,
            file_ids=file_ids,
            llm_configs=llm_configs,
        )
    except Exception as exc:
        logger.warning("Interviewer 工具调用失败: %s", exc)

    logger.info(
        "Interviewer 组装回复中 | 工具来源=%s | 有工具上下文=%s | 有RAG上下文=%s",
        tool_sources,
        bool(tool_context),
        bool(rag_context),
    )

    # 组装系统提示词（基础 + 心情随动 + 按需技能插件）
    base_system_prompt = load_prompt_section("interviewer.system")
    try:
        mood_prompt = load_prompt_section("skill.mood_empathy")
        base_system_prompt += "\n\n" + mood_prompt
    except KeyError:
        logger.warning("skill.mood_empathy prompt section not found, skipping")

    skill_mode = state.get("skill_mode")
    if skill_mode:
        skill_section_map = {
            "parent_comm": "skill.parent_comm",
            "error_analysis": "skill.error_analysis",
        }
        section_key = skill_section_map.get(skill_mode)
        if section_key:
            try:
                skill_prompt = load_prompt_section(section_key)
                base_system_prompt += "\n\n" + skill_prompt
                logger.info("Interviewer 已激活技能插件: %s", skill_mode)
            except KeyError:
                logger.warning("Skill prompt section '%s' not found, skipping", section_key)

    # 提示词
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", base_system_prompt),
            ("placeholder", "{messages}"),
            ("user", "最新输入：{current_input}\n{format_instructions}"),
        ]
    )

    try:
        formatted_messages = prompt.format_messages(
            messages=messages,
            current_intent=json.dumps(current_intent, ensure_ascii=False),
            current_input=current_input,
            rag_context=rag_context or "",
            tool_context=tool_context or "",
            memory_context=memory_context_str,
            format_instructions=FORMAT_INSTRUCTIONS,
        )
        render_agent_prompt("interviewer", formatted_messages)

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
                extra_body={"enable_thinking": True},
            )

            raw_output = ""
            reasoning_content = ""

            async for chunk in completion:
                delta = chunk.choices[0].delta

                reasoning_delta = _normalize_openai_delta_text(getattr(delta, "reasoning_content", ""))
                if reasoning_delta:
                    reasoning_content += reasoning_delta
                    await adispatch_custom_event(
                        "interviewer_reasoning",
                        {"content": reasoning_delta},
                        config=config,
                    )

                content_delta = _normalize_openai_delta_text(getattr(delta, "content", ""))
                if content_delta:
                    raw_output += content_delta
                    await adispatch_custom_event(
                        "interviewer_content",
                        {"content": content_delta},
                        config=config,
                    )
        except Exception as exc:
            logger.warning("Interviewer 原生流式调用失败，回退 LangChain: %s", exc)
            chain = prompt | llm | StrOutputParser()
            raw_output = await chain.ainvoke(
                {
                    "messages": messages,
                    "current_intent": json.dumps(current_intent, ensure_ascii=False),
                    "current_input": current_input,
                    "rag_context": rag_context or "",
                    "tool_context": tool_context or "",
                    "memory_context": memory_context_str,
                    "format_instructions": FORMAT_INSTRUCTIONS,
                }
            )
            reasoning_content = ""

        logger.info("Interviewer 原始输出: %s", raw_output[:400])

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

        def extract_reply_from_text(text: str) -> str:
            reply_match = re.search(r'"reply_to_user"\s*:\s*"((?:[^"\\]|\\.)*)', text)
            if reply_match:
                return reply_match.group(1).replace('\\"', '"').replace('\\n', '\n').replace('\\t', '\t')
            return ""

        result = extract_json_from_output(raw_output)
        
        if result is None:
            extracted_reply = extract_reply_from_text(raw_output)
            if extracted_reply:
                result = {
                    "reply_to_user": extracted_reply,
                    "updated_intent": current_intent
                }
                logger.info("Interviewer 从原始输出提取到 reply_to_user")
            else:
                result = {
                    "reply_to_user": raw_output if raw_output.strip() else "请告诉我你的学科、主题、学段等信息，我来帮你整理教学方案。",
                    "updated_intent": current_intent
                }
                logger.warning("Interviewer JSON 解析失败，使用原始输出作为回复")

        reply = result.get("reply_to_user", "")
        new_intent = result.get("updated_intent", current_intent)

    except Exception as exc:
        logger.error("Interviewer LLM 调用失败: %s", exc, exc_info=True)
        return {
            "messages": [
                AIMessage(
                    content="抱歉，我刚刚没能完整理解您的诉求。您可以再描述一下主题、学段，或者告诉我希望我参考哪份资料。"
                )
            ],
            "error_occurred": True,
            "current_stage": "clarifying",
            "next_best_action": "继续通过对话补齐缺失信息。",
            "tool_summary": display_summary,
            "tool_sources": tool_sources,
        }

    missing_fields = _find_missing_fields(new_intent)
    plan_steps = [
        "继续补齐教学任务的关键信息" if missing_fields else "关键信息已齐备，可以进入蓝图设计",
        "结合附件、知识库、网页搜索与 PDF 检索结果完善方案" if (rag_context or tool_context) else "基于当前对话信息完善方案",
        "在信息足够后输出教学蓝图",
    ]

    logger.info(
        "Interviewer 准备完成 | 缺失字段=%s | 是否完整=%s | 回复预览=%s",
        missing_fields,
        bool(new_intent.get("is_complete")),
        reply[:200],
    )

    return {
        "teacher_intent": new_intent,
        "messages": [AIMessage(content=reply)],
        "current_stage": "clarifying",
        "missing_fields": missing_fields,
        "plan_steps": plan_steps,
        "next_best_action": (
            f"优先补齐这些信息：{'、'.join(missing_fields)}。"
            if missing_fields
            else "信息已基本齐备，下一步可以生成教学蓝图。"
        ),
        "user_confirmation_required": False,
        "tool_summary": display_summary,
        "tool_sources": tool_sources,
        "reasoning_content": reasoning_content or None,
    }
