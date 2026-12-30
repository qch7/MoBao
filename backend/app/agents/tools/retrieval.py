import asyncio
import logging
import uuid
from typing import Iterable

import httpx
from langchain_community.utilities import SerpAPIWrapper
from sqlalchemy import select

from app.agents.core.openai_client import shared_ssl_context
from app.config import settings
from app.database import AsyncSessionLocal
from app.entity.db import DBUploadedFile
from app.agents.services.rag_service import rag_service

logger = logging.getLogger(__name__)


class AgentRetrievalToolset:
    def _web_search_provider(self) -> str:
        if settings.TAVILY_API_KEY:
            return "tavily"
        if settings.SERPAPI_API_KEY:
            return "serpapi"
        return "serpapi"

    def _score_file_match(self, file: DBUploadedFile, query: str) -> int:
        if not query:
            return 1
        query_lower = query.lower()
        score = 0
        if query_lower in (file.filename or "").lower():
            score += 5
        if query_lower in (file.description or "").lower():
            score += 3
        if query_lower in (file.extracted_content or "").lower():
            score += 8
        return score

    async def search_uploaded_files(
        self,
        session_id: str,
        query: str = "",
        limit: int = 3,
        file_ids: Iterable[str] | None = None,
    ) -> str:
        logger.info(
            "Agent retrieval started | tool=search_uploaded_files | session_id=%s | query=%s | limit=%s | file_ids=%s",
            session_id,
            query,
            limit,
            list(file_ids or []),
        )
        async with AsyncSessionLocal() as db:
            try:
                parsed_session_id = uuid.UUID(str(session_id))
            except Exception:
                logger.warning(
                    "Agent retrieval aborted | tool=search_uploaded_files | reason=invalid_session_id | session_id=%s",
                    session_id,
                )
                return "当前会话 ID 无效，无法检索上传文件。"

            stmt = select(DBUploadedFile).where(DBUploadedFile.session_id == parsed_session_id)
            if file_ids:
                parsed_ids = []
                for file_id in file_ids:
                    try:
                        parsed_ids.append(uuid.UUID(str(file_id)))
                    except Exception:
                        continue
                if parsed_ids:
                    stmt = stmt.where(DBUploadedFile.id.in_(parsed_ids))
            result = await db.execute(stmt)
            files = result.scalars().all()

        if not files:
            logger.info("Agent retrieval finished | tool=search_uploaded_files | matched_files=0")
            return "当前会话还没有可供检索的已解析文件。"

        ranked_files = sorted(files, key=lambda item: self._score_file_match(item, query), reverse=True)
        selected = []
        for file in ranked_files:
            if not file.extracted_content:
                continue
            if query and self._score_file_match(file, query) <= 0:
                continue
            selected.append(file)
            if len(selected) >= limit:
                break
        if not selected:
            selected = [file for file in ranked_files if file.extracted_content][:limit]
        if not selected:
            logger.info(
                "Agent retrieval finished | tool=search_uploaded_files | selected_files=0 | parsed_files=%s",
                len(files),
            )
            return "文件已上传，但还没有可用的解析文本。"

        snippets: list[str] = []
        for file in selected:
            content = (file.extracted_content or "").strip()
            # 视频/图片的 extracted_content 是 keyframe 描述或视觉解析，整体信息量就那么多，截掉就废了
            if file.file_type in ("video", "image"):
                snippet = content
            elif query and query.lower() in content.lower():
                idx = content.lower().find(query.lower())
                start = max(idx - 180, 0)
                end = min(idx + 420, len(content))
                snippet = content[start:end]
            else:
                snippet = content[:600]
            snippets.append(f"[文件: {file.filename}]\n{snippet}")

        output = "\n\n".join(snippets)
        logger.info(
            "Agent retrieval finished | tool=search_uploaded_files | selected_files=%s | result_length=%s",
            len(selected),
            len(output),
        )
        return output

    async def _web_search_serpapi(self, query: str) -> str:
        if not settings.SERPAPI_API_KEY:
            logger.warning("Agent retrieval skipped | tool=web_search | provider=serpapi | reason=missing_key")
            return "未配置 SERPAPI_API_KEY，暂时无法进行网页搜索。"
        try:
            search = SerpAPIWrapper(
                serpapi_api_key=settings.SERPAPI_API_KEY,
                params={"hl": "zh-cn", "gl": "cn"},
            )
            result = await asyncio.to_thread(search.run, query)
            return result or "网页搜索未返回有效结果。"
        except Exception as exc:
            logger.warning("Web search failed | provider=serpapi | error=%s", exc)
            return f"网页搜索失败：{exc}"

    async def _web_search_tavily(self, query: str) -> str:
        if not settings.TAVILY_API_KEY:
            logger.warning("Agent retrieval skipped | tool=web_search | provider=tavily | reason=missing_key")
            return "未配置 TAVILY_API_KEY，暂时无法进行网页搜索。"

        payload = {
            "api_key": settings.TAVILY_API_KEY,
            "query": query,
            "search_depth": settings.TAVILY_SEARCH_DEPTH,
            "max_results": settings.TAVILY_MAX_RESULTS,
            "include_answer": True,
            "include_raw_content": False,
        }
        try:
            async with httpx.AsyncClient(timeout=30.0, verify=shared_ssl_context()) as client:
                response = await client.post("https://api.tavily.com/search", json=payload)
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            logger.warning("Web search failed | provider=tavily | error=%s", exc)
            return f"网页搜索失败：{exc}"

        answer = str(data.get("answer", "")).strip()
        results = data.get("results") or []
        lines: list[str] = []
        if answer:
            lines.append(f"概览：{answer}")
        for index, item in enumerate(results[: settings.TAVILY_MAX_RESULTS], 1):
            title = str(item.get("title", "")).strip()
            content = str(item.get("content", "")).strip()
            url = str(item.get("url", "")).strip()
            snippet = content[:280] + ("..." if len(content) > 280 else "")
            lines.append(f"[结果{index}] {title}\n{snippet}\n来源：{url}")

        return "\n\n".join(lines) if lines else "网页搜索未返回有效结果。"

    async def web_search(self, query: str) -> str:
        provider = self._web_search_provider()
        logger.info(
            "Agent retrieval started | tool=web_search | provider=%s | query=%s",
            provider,
            query,
        )

        if provider == "tavily":
            final_result = await self._web_search_tavily(query)
        else:
            final_result = await self._web_search_serpapi(query)

        logger.info(
            "Agent retrieval finished | tool=web_search | provider=%s | result_length=%s | result_preview=%s",
            provider,
            len(final_result),
            final_result[:200],
        )
        return final_result

    async def search_knowledge_base(
        self,
        query: str,
        user_id: str = None,
        knowledge_source: str = "system",
        library_id: str = None,
        top_k: int = 5,
    ) -> str:
        logger.info(
            "Agent retrieval started | tool=search_knowledge_base | source=%s | library_id=%s | query=%s",
            knowledge_source,
            library_id,
            query,
        )
        async with AsyncSessionLocal() as db:
            try:
                include_system = knowledge_source in ("system", "all")
                include_personal = knowledge_source in ("personal", "all")

                results = await rag_service.search(
                    db=db,
                    query=query,
                    top_k=top_k,
                    user_id=user_id,
                    library_id=library_id,
                    include_system=include_system,
                    include_personal=include_personal,
                )
            except Exception as e:
                logger.warning("Knowledge base search failed | error=%s", e)
                return "知识库检索失败，请稍后重试。"

        if not results:
            logger.info("Agent retrieval finished | tool=search_knowledge_base | results=0")
            return "知识库中未找到相关内容。"

        snippets: list[str] = []
        for i, item in enumerate(results, 1):
            content = item.get("content", "").strip()
            filename = item.get("filename") or item.get("metadata", {}).get("filename", "未知来源")
            source_label = "系统知识库" if item.get("source") == "system" else f"个人知识库: {item.get('library_name', '未知')}"
            relevance = ""
            if item.get("distance") is not None:
                relevance = f"相关度: {((1 - item['distance']) * 100):.0f}%"
            snippets.append(f"[{source_label} | {filename}]{f' {relevance}' if relevance else ''}\n{content[:500]}{'...' if len(content) > 500 else ''}")

        output = "\n\n".join(snippets)
        logger.info(
            "Agent retrieval finished | tool=search_knowledge_base | results=%s | result_length=%s",
            len(results),
            len(output),
        )
        return output


agent_retrieval_toolset = AgentRetrievalToolset()
