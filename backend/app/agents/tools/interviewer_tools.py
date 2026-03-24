import json
import logging

from langchain_core.messages import ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI

from app.agents.tools.pdf_page_tools import pdf_page_toolset
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.tools.retrieval import agent_retrieval_toolset

logger = logging.getLogger(__name__)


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


def _build_interviewer_tools(session_id: str, file_ids: list[str]) -> list[StructuredTool]:
    async def search_uploaded_files(query: str = "") -> str:
        return await agent_retrieval_toolset.search_uploaded_files(
            session_id=session_id,
            query=query,
            file_ids=file_ids,
        )

    async def web_search(query: str) -> str:
        return await agent_retrieval_toolset.web_search(query)

    async def search_pdf_pages(
        query: str,
        grade: str = "",
        subject: str = "",
        top_k: int = 3,
        prefer_vector: bool = True,
    ) -> str:
        return await pdf_page_toolset.search_pdf_pages(
            query=query,
            top_k=top_k,
            grade=grade or None,
            subject=subject or None,
            prefer_vector=prefer_vector,
        )

    async def inspect_pdf_page_image(image_path: str) -> str:
        return await pdf_page_toolset.inspect_pdf_page_image(image_path=image_path)

    return [
        StructuredTool.from_function(
            coroutine=search_uploaded_files,
            name="search_uploaded_files",
            description=(
                "查询当前会话已上传文件中的解析结果。"
                "如果老师问“这个附件/图片/资料是什么内容”，优先使用这个工具。"
                "适用于已上传的图片、PDF、PPT、Word 等文件。"
            ),
        ),
        StructuredTool.from_function(
            coroutine=web_search,
            name="web_search",
            description="联网搜索背景知识、案例、定义或拓展信息。",
        ),
        StructuredTool.from_function(
            coroutine=search_pdf_pages,
            name="search_pdf_pages",
            description=(
                "在已建立索引的 PDF 页面库中查找相关页面，返回文件名、页码、图片路径和分数。"
                "仅在老师明确提到 PDF、试卷、教材、真题、某一页、某一道题时使用。"
            ),
        ),
        StructuredTool.from_function(
            coroutine=inspect_pdf_page_image,
            name="inspect_pdf_page_image",
            description=(
                "读取 search_pdf_pages 返回的真实 image_path 并解析页面内容。"
                "只能使用 search_pdf_pages 的真实返回路径，不能自己编造。"
            ),
        ),
    ]


async def collect_interviewer_tool_context(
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

    tools = _build_interviewer_tools(session_id=session_id, file_ids=file_ids)
    tool_map = {tool.name: tool for tool in tools}
    bound_llm = llm.bind_tools(tools)

    research_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", load_prompt_section("interviewer.research")),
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
    tool_raw_results: list[str] = []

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

            # 保留原始工具结果，确保最终上下文不丢失实际数据
            result_str = str(result).strip()
            if result_str:
                tool_raw_results.append(f"[{tool_call['name']} 返回结果]\n{result_str}")

            working_messages.append(ToolMessage(content=result, tool_call_id=tool_call["id"]))

    # 将原始工具结果与 LLM 摘要合并，防止摘要遗漏关键信息
    parts: list[str] = []
    if tool_raw_results:
        parts.append("\n\n".join(tool_raw_results))
    llm_summary = research_summary.strip()
    if llm_summary and llm_summary != "不需要额外检索":
        parts.append(f"[研究摘要]\n{llm_summary}")

    final_context = "\n\n".join(parts)
    logger.info(
        "Interviewer research summary ready | tools_used=%s | context_length=%s | summary_preview=%s",
        used_tools,
        len(final_context),
        final_context[:200],
    )
    return final_context, used_tools
