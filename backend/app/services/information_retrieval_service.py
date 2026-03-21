import asyncio
import logging
import uuid
from typing import Iterable

from langchain_community.utilities import SerpAPIWrapper
from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.db import DBUploadedFile

logger = logging.getLogger(__name__)


class InformationRetrievalService:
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
            "Information retrieval started | tool=search_uploaded_files | session_id=%s | query=%s | limit=%s | file_ids=%s",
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
                    "Information retrieval aborted | tool=search_uploaded_files | reason=invalid_session_id | session_id=%s",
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
            logger.info("Information retrieval finished | tool=search_uploaded_files | matched_files=0")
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
                "Information retrieval finished | tool=search_uploaded_files | selected_files=0 | parsed_files=%s",
                len(files),
            )
            return "文件已上传，但还没有可用的解析文本。"

        snippets: list[str] = []
        for file in selected:
            content = (file.extracted_content or "").strip()
            if query and query.lower() in content.lower():
                idx = content.lower().find(query.lower())
                start = max(idx - 180, 0)
                end = min(idx + 420, len(content))
                snippet = content[start:end]
            else:
                snippet = content[:600]
            snippets.append(f"[文件: {file.filename}]\n{snippet}")

        output = "\n\n".join(snippets)
        logger.info(
            "Information retrieval finished | tool=search_uploaded_files | selected_files=%s | result_length=%s",
            len(selected),
            len(output),
        )
        return output

    async def web_search(self, query: str) -> str:
        logger.info("Information retrieval started | tool=web_search | query=%s", query)
        if not settings.SERPAPI_API_KEY:
            logger.warning(
                "Information retrieval skipped | tool=web_search | reason=missing_serpapi_key"
            )
            return "未配置 SERPAPI_API_KEY，暂时无法进行网页搜索。"
        try:
            search = SerpAPIWrapper(
                serpapi_api_key=settings.SERPAPI_API_KEY,
                params={"hl": "zh-cn", "gl": "cn"},
            )
            result = await asyncio.to_thread(search.run, query)
            final_result = result or "网页搜索未返回有效结果。"
            logger.info(
                "Information retrieval finished | tool=web_search | result_length=%s | result_preview=%s",
                len(final_result),
                final_result[:200],
            )
            return final_result
        except Exception as exc:
            logger.warning("Web search failed: %s", exc)
            return f"网页搜索失败：{exc}"


information_retrieval_service = InformationRetrievalService()
