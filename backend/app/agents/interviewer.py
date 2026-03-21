import json
import logging
from typing import Optional

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.agents.state import SystemState
from app.models.schemas import TeachingIntent
from app.services.information_retrieval_service import information_retrieval_service
from app.services.pdf_page_search_service import pdf_page_search_service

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
    reply_to_user: str = Field(description="回复给教师的自然语言内容")
    updated_intent: Optional[TeachingIntent] = Field(
        default=None,
        description="更新后的教学意图；如果模型漏掉该字段，服务端会回退到当前意图。",
    )


def _extract_first_pdf_image_path(raw_result: str) -> str:
    try:
        payload = json.loads(raw_result)
    except Exception:
        return ""
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list) or not results:
        return ""
    first = results[0]
    if not isinstance(first, dict):
        return ""
    image_path = first.get("image_path", "")
    return image_path if isinstance(image_path, str) else ""


def _looks_like_placeholder_path(image_path: str) -> bool:
    if not image_path:
        return True
    normalized = image_path.strip().lower()
    return "path_to_image" in normalized or "from_search" in normalized or "placeholder" in normalized


async def _repair_interviewer_json(
    llm: ChatOpenAI,
    raw_output: str,
    current_intent: dict,
) -> InterviewerOutput:
    parser = PydanticOutputParser(pydantic_object=InterviewerOutput)
    repair_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """你是一个 JSON 修复器。你会收到一段本应表示 InterviewerOutput 的文本，但它可能不是合法 JSON。

你的任务：
1. 修复为合法 JSON
2. 保留 reply_to_user 的原始语义
3. 确保包含 updated_intent 字段
4. 只输出合法 JSON，不要输出任何解释

{format_instructions}
""",
            ),
            (
                "user",
                "current_intent={current_intent}\nraw_output={raw_output}",
            ),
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


async def _collect_tool_context(
    llm: ChatOpenAI,
    messages,
    current_input: str,
    current_intent: dict,
    session_id: str,
    file_ids: list[str],
) -> tuple[str, list[str]]:
    logger.info(
        "Interviewer research phase started | session_id=%s | file_count=%s | current_input=%s",
        session_id,
        len(file_ids or []),
        current_input[:120],
    )

    async def search_uploaded_files(query: str = "") -> str:
        return await information_retrieval_service.search_uploaded_files(
            session_id=session_id,
            query=query,
            file_ids=file_ids,
        )

    async def web_search(query: str) -> str:
        return await information_retrieval_service.web_search(query)

    async def search_pdf_pages(
        query: str,
        grade: str = "",
        subject: str = "",
        top_k: int = 3,
        prefer_vector: bool = True,
    ) -> str:
        return await pdf_page_search_service.search_pdf_pages(
            query=query,
            top_k=top_k,
            grade=grade or None,
            subject=subject or None,
            prefer_vector=prefer_vector,
        )

    async def inspect_pdf_page_image(image_path: str) -> str:
        return await pdf_page_search_service.inspect_pdf_page_image(image_path=image_path)

    tools = [
        StructuredTool.from_function(
            coroutine=search_uploaded_files,
            name="search_uploaded_files",
            description=(
                "查询当前会话已上传文件中的解析结果。"
                "如果老师说‘这个附件/这张图/这份资料是什么内容’，优先使用这个工具。"
                "它适用于已上传的图片、PDF、PPT、Word 等文件。"
            ),
        ),
        StructuredTool.from_function(
            coroutine=web_search,
            name="web_search",
            description="联网搜索背景知识、案例、定义、拓展信息。",
        ),
        StructuredTool.from_function(
            coroutine=search_pdf_pages,
            name="search_pdf_pages",
            description=(
                "在已经建立索引的 PDF 页面库中查找相关页面，返回文件名、页码、图片路径和分数。"
                "只在老师明确提到 PDF、试卷、教材、真题、某页、某题时使用。"
            ),
        ),
        StructuredTool.from_function(
            coroutine=inspect_pdf_page_image,
            name="inspect_pdf_page_image",
            description=(
                "读取 search_pdf_pages 返回的真实 image_path 并用多模态模型解析页面内容。"
                "只能使用 search_pdf_pages 结果中的真实路径，不能自己编造路径。"
            ),
        ),
    ]
    tool_map = {tool.name: tool for tool in tools}
    bound_llm = llm.bind_tools(tools)

    research_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """你是教学需求访谈助手的研究模块。你的任务不是直接回答老师，而是先判断是否需要调用工具补充信息。

工具使用规则：
1. 如果当前轮有上传文件，且老师在问“这张图/这个图片/这个附件/这份资料是什么内容”，优先调用 search_uploaded_files。
2. 对于上传图片，不要优先调用 search_pdf_pages。
3. 只有当老师明确提到 PDF、试卷、教材、真题、某一页、某一道题时，才调用 search_pdf_pages。
4. 只有当 search_pdf_pages 已经返回真实 image_path，且你确实需要进一步读图时，才调用 inspect_pdf_page_image。
5. inspect_pdf_page_image 的 image_path 必须来自上一轮 search_pdf_pages 的真实返回，不能自己编造占位符。
6. 如果老师明确要求联网搜索，或问题确实需要外部资料，调用 web_search。
7. 如果现有上下文已经足够，不要滥用工具。
8. 完成工具调用后，只输出一段简短中文研究摘要；如果不需要工具，也直接输出“不需要额外检索”。
""",
            ),
            ("placeholder", "{messages}"),
            (
                "user",
                "当前已识别教学意图：{current_intent}\n"
                "当前轮上传文件数量：{file_count}\n"
                "最新用户输入：{current_input}\n"
                "请按需调用工具，然后输出研究摘要。",
            ),
        ]
    )

    base_messages = research_prompt.format_messages(
        messages=messages,
        current_intent=json.dumps(current_intent, ensure_ascii=False),
        current_input=current_input,
        file_count=len(file_ids or []),
    )

    working_messages = list(base_messages)
    research_summary = ""
    used_tools: list[str] = []
    last_pdf_search_result = ""

    for _ in range(4):
        ai_message = await bound_llm.ainvoke(working_messages)
        working_messages.append(ai_message)

        if not getattr(ai_message, "tool_calls", None):
            research_summary = ai_message.content if isinstance(ai_message.content, str) else ""
            logger.info(
                "Interviewer research phase completed without additional tool calls | summary_preview=%s",
                research_summary[:200],
            )
            break

        for tool_call in ai_message.tool_calls:
            tool = tool_map.get(tool_call["name"])
            if not tool:
                continue

            tool_args = dict(tool_call.get("args", {}))
            if tool_call["name"] == "inspect_pdf_page_image":
                requested_path = str(tool_args.get("image_path", "") or "")
                if _looks_like_placeholder_path(requested_path):
                    resolved_path = _extract_first_pdf_image_path(last_pdf_search_result)
                    if resolved_path:
                        logger.info(
                            "Interviewer tool args corrected | tool=inspect_pdf_page_image | from=%s | to=%s",
                            requested_path,
                            resolved_path,
                        )
                        tool_args["image_path"] = resolved_path

            if tool_call["name"] not in used_tools:
                used_tools.append(tool_call["name"])

            logger.info(
                "Interviewer tool call requested | tool=%s | args=%s",
                tool_call["name"],
                json.dumps(tool_args, ensure_ascii=False),
            )
            try:
                result = await tool.ainvoke(tool_args)
                if tool_call["name"] == "search_pdf_pages":
                    last_pdf_search_result = str(result)
                logger.info(
                    "Interviewer tool call finished | tool=%s | result_preview=%s | result_length=%s",
                    tool_call["name"],
                    str(result)[:200],
                    len(str(result)),
                )
            except Exception as exc:
                logger.warning("Tool %s failed: %s", tool_call["name"], exc)
                result = f"{tool_call['name']} 执行失败：{exc}"

            working_messages.append(ToolMessage(content=result, tool_call_id=tool_call["id"]))

    final_summary = research_summary.strip()
    logger.info(
        "Interviewer research summary ready | tools_used=%s | summary_preview=%s",
        used_tools,
        final_summary[:200],
    )
    return final_summary, used_tools


async def interviewer_node(state: SystemState) -> dict:
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    current_intent = state.get("teacher_intent", {})
    rag_context = state.get("rag_context", "")
    session_id = state.get("session_id", "")
    file_ids = state.get("file_ids", []) or []

    parser = PydanticOutputParser(pydantic_object=InterviewerOutput)

    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get("interviewer") or llm_configs.get("default") or {}
    from app.config import settings

    llm = ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
    )

    tool_context = ""
    tool_sources: list[str] = []
    try:
        tool_context, tool_sources = await _collect_tool_context(
            llm=llm,
            messages=messages,
            current_input=current_input,
            current_intent=current_intent,
            session_id=session_id,
            file_ids=file_ids,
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
            (
                "system",
                """你是一名专业的教学设计访谈助手。你的任务是通过多轮对话理解教师需求，并在需要时结合系统提供的附件解析结果、网页搜索结果和 PDF 页面检索结果，让回复更具体、更有帮助。

当前已识别的教学意图（JSON）：
{current_intent}

以下是系统已整理出的参考资料（可能为空）：
--- 参考资料开始 ---
{rag_context}
--- 参考资料结束 ---

以下是你刚刚按需调用工具得到的补充信息（可能为空）：
--- 工具补充信息开始 ---
{tool_context}
--- 工具补充信息结束 ---

工作规则：
1. 如果老师询问上传图片、附件、资料内容，优先基于工具补充信息直接回答。
2. 如果工具已经返回了图片解析或 PDF 页面解析结果，请把这些内容转成老师能直接理解的说明，不要只复述路径。
3. 回答之后，继续识别还缺哪些关键教学信息。
4. 每轮最多追问 1-2 个最关键的问题。
5. 如果收集到新信息，请同步更新教学意图。
6. 如果需求已经足够完整，可以在 updated_intent 中将 is_complete 设为 true，并明确告诉老师下一步可以进入蓝图设计。

你必须严格返回 JSON，不要输出 JSON 之外的文字：
{format_instructions}""",
            ),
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
            format_instructions=parser.get_format_instructions(),
        )
        raw_response = await llm.ainvoke(formatted_messages)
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
            "tool_summary": tool_context,
            "tool_sources": tool_sources,
        }

    reply = response_model.reply_to_user
    intent_model = response_model.updated_intent or (TeachingIntent(**current_intent) if current_intent else TeachingIntent())
    new_intent = intent_model.model_dump()
    missing_fields = _find_missing_fields(new_intent)
    plan_steps = [
        "继续补齐教学任务的关键信息" if missing_fields else "关键信息已齐备，可以进入蓝图设计",
        "结合附件、知识库、网页搜索与 PDF 检索结果完善方案" if (rag_context or tool_context) else "基于当前对话信息完善方案",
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
        "tool_summary": tool_context,
        "tool_sources": tool_sources,
    }
