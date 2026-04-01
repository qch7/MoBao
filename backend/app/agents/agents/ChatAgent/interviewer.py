import json
import logging
from typing import Optional

from langchain_core.messages import AIMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.core.state import SystemState
from app.agents.debug.prompt_debug import render_agent_prompt
from .tool.interviewer_tools import collect_interviewer_tool_context
from app.entity.schemas import TeachingIntent
from app.agents.memory.memory_formatter import format_memory_context

logger = logging.getLogger(__name__)


REQUIRED_INTENT_FIELDS = {
    "subject": "学科",
    "topic": "主题",
    "grade_level": "学段",
    "duration": "课时",
    "teaching_goals": "教学目标",
    "knowledge_points": "知识点",
}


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


class InterviewerOutput(BaseModel):
    reply_to_user: str = Field(description="回复给老师的自然语言内容")
    updated_intent: Optional[TeachingIntent] = Field(
        default=None,
        description="更新后的教学意图；如果模型漏掉该字段，服务端会回退到当前意图。",
    )


async def _repair_interviewer_json(
    llm,
    raw_output: str,
    current_intent: dict,
) -> InterviewerOutput:
    parser = PydanticOutputParser(pydantic_object=InterviewerOutput)
    repair_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("interviewer.repair_json")),
            ("user", "current_intent={current_intent}\nraw_output={raw_output}"),
        ]
    )
    repair_chain = repair_prompt | llm | parser
    repaired = await repair_chain.ainvoke(
        {
            "current_intent": json.dumps(current_intent, ensure_ascii=False),
            "raw_output": raw_output,
            "format_instructions": parser.get_format_instructions(),
        }
    )
    logger.info(
        "Interviewer JSON repaired successfully | raw_preview=%s | repaired_reply_preview=%s",
        raw_output[:200],
        repaired.reply_to_user[:200],
    )
    return repaired


async def interviewer_node(state: SystemState) -> dict:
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
        f"Interviewer node started | grade={current_intent.get('grade_level')} | "
        f"subject={current_intent.get('subject')} | topic={current_intent.get('topic')}"
    )

    parser = PydanticOutputParser(pydantic_object=InterviewerOutput)
    llm = create_agent_llm(state, "interviewer")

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
        logger.warning("Interviewer tool collection failed: %s", exc)

    logger.info(
        "Interviewer node assembling final response | tool_sources=%s | has_tool_context=%s | has_rag_context=%s",
        tool_sources,
        bool(tool_context),
        bool(rag_context),
    )

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("interviewer.system")),
            ("placeholder", "{messages}"),
            ("user", "最新输入：{current_input}"),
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
            format_instructions=parser.get_format_instructions(),
        )
        render_agent_prompt("interviewer", formatted_messages)
        
        # 不要向 llm.ainvoke 传递组装好的 Message 列表，而是用 LCEL chain
        # 否则 astream_events 无法正确追踪 LLM 调用的内部 stream chunk！
        chain = prompt | llm
        raw_response = await chain.ainvoke(
            {
                "messages": messages,
                "current_intent": json.dumps(current_intent, ensure_ascii=False),
                "current_input": current_input,
                "rag_context": rag_context or "",
                "tool_context": tool_context or "",
                "memory_context": memory_context_str,
                "format_instructions": parser.get_format_instructions(),
            }
        )
        raw_output = raw_response.content if hasattr(raw_response, "content") else str(raw_response)
        logger.info("Interviewer raw output received | preview=%s", raw_output[:400])

        try:
            response_model = parser.parse(raw_output)
        except Exception as parse_exc:
            logger.warning(
                "Interviewer output parsing failed, attempting repair | error=%s | raw_preview=%s",
                parse_exc,
                raw_output[:400],
            )
            response_model = await _repair_interviewer_json(
                llm=llm,
                raw_output=raw_output,
                current_intent=current_intent,
            )
    except Exception as exc:
        logger.error("Interviewer LLM call failed: %s", exc, exc_info=True)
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

    reply = response_model.reply_to_user
    intent_model = response_model.updated_intent or (
        TeachingIntent(**current_intent) if current_intent else TeachingIntent()
    )
    new_intent = intent_model.model_dump()
    missing_fields = _find_missing_fields(new_intent)
    plan_steps = [
        "继续补齐教学任务的关键信息" if missing_fields else "关键信息已齐备，可以进入蓝图设计",
        "结合附件、知识库、网页搜索与 PDF 检索结果完善方案"
        if (rag_context or tool_context)
        else "基于当前对话信息完善方案",
        "在信息足够后输出教学蓝图",
    ]

    logger.info(
        "Interviewer final output ready | missing_fields=%s | is_complete=%s | reply_preview=%s",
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
    }
