"""
将 SkillRegistry 中的技能适配为 LangChain StructuredTool，
供 ChatAgent 的工具调用循环使用。
"""

from __future__ import annotations

import logging
import uuid

from langchain_core.tools import StructuredTool
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.entity.db import DBUploadedFile
from app.entity.schemas import FileType
from app.agents.skills.registry import skill_registry

logger = logging.getLogger(__name__)

# 文件类型 → 技能名称映射
_FILE_TYPE_SKILL_MAP: dict[str, str] = {
    FileType.PDF: "pdf_summarizer",
    FileType.WORD: "word_summarizer",
    FileType.TEXT: "text_summarizer",
}


def _score_file_match(file: DBUploadedFile, query: str) -> int:
    """文件匹配评分，与 retrieval.py 保持一致。"""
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


def _detect_file_type(filename: str) -> str:
    """根据文件扩展名检测文件类型，返回 FileType 值。"""
    import os
    ext = os.path.splitext(filename)[1].lower()
    ext_map = {
        ".pdf": FileType.PDF,
        ".doc": FileType.WORD,
        ".docx": FileType.WORD,
        ".txt": FileType.TEXT,
        ".md": FileType.TEXT,
        ".markdown": FileType.TEXT,
        ".html": FileType.TEXT,
        ".htm": FileType.TEXT,
        ".css": FileType.TEXT,
        ".js": FileType.TEXT,
        ".ts": FileType.TEXT,
        ".jsx": FileType.TEXT,
        ".tsx": FileType.TEXT,
        ".csv": FileType.TEXT,
        ".json": FileType.TEXT,
        ".xml": FileType.TEXT,
        ".yaml": FileType.TEXT,
        ".yml": FileType.TEXT,
        ".ini": FileType.TEXT,
        ".conf": FileType.TEXT,
        ".log": FileType.TEXT,
        ".sql": FileType.TEXT,
        ".py": FileType.TEXT,
        ".java": FileType.TEXT,
        ".c": FileType.TEXT,
        ".cpp": FileType.TEXT,
        ".h": FileType.TEXT,
    }
    return ext_map.get(ext, FileType.OTHER)


def build_summarize_document_tool(
    session_id: str,
    file_ids: list[str],
    llm_configs: dict | None = None,
) -> StructuredTool:
    """构建 summarize_document 工具供 interviewer 使用。"""

    async def summarize_document(
        query: str = "",
        keyword: str = "",
    ) -> str:
        """总结已上传的文档内容。"""
        logger.info(
            "summarize_document called | session_id=%s | query=%s | keyword=%s | file_ids=%s",
            session_id, query, keyword, file_ids,
        )

        # 1. 从数据库查询会话文件
        async with AsyncSessionLocal() as db:
            try:
                parsed_session_id = uuid.UUID(str(session_id))
            except Exception:
                return "当前会话 ID 无效，无法检索上传文件。"

            stmt = select(DBUploadedFile).where(
                DBUploadedFile.session_id == parsed_session_id
            )
            if file_ids:
                parsed_ids = []
                for fid in file_ids:
                    try:
                        parsed_ids.append(uuid.UUID(str(fid)))
                    except Exception:
                        continue
                if parsed_ids:
                    stmt = stmt.where(DBUploadedFile.id.in_(parsed_ids))
            result = await db.execute(stmt)
            files = result.scalars().all()

        if not files:
            return "当前会话还没有已上传的文件，无法生成摘要。"

        # 2. 用 query 匹配最相关的文件
        if query:
            ranked = sorted(
                files,
                key=lambda f: _score_file_match(f, query),
                reverse=True,
            )
            target = ranked[0]
        else:
            # 没有 query 时取最新上传的（或第一个有内容的）
            with_content = [f for f in files if (f.extracted_content or "").strip()]
            target = with_content[0] if with_content else files[0]

        text = (target.extracted_content or "").strip()
        if not text:
            return f"文件「{target.filename}」的内容尚未解析完成，无法生成摘要。"

        # 3. 根据文件类型选择对应技能
        file_type = target.file_type or _detect_file_type(target.filename)
        skill_name = _FILE_TYPE_SKILL_MAP.get(file_type)
        if not skill_name:
            # 对于不在映射中的类型，回退到 text_summarizer
            skill_name = "text_summarizer"

        try:
            skill = skill_registry.get(skill_name)
        except KeyError:
            return f"暂不支持「{file_type}」类型文件的摘要生成。"

        # 4. 解析 LLM 配置
        cfg = (llm_configs or {}).get("interviewer") or (llm_configs or {}).get("default")

        # 5. 执行技能
        logger.info(
            "summarize_document dispatching | file=%s | type=%s | skill=%s | keyword=%s",
            target.filename, file_type, skill_name, keyword,
        )
        result = await skill.execute(
            state={},
            text=text,
            keyword=keyword,
            llm_config=cfg,
        )
        summary = result.get("summary", "摘要生成失败。")
        return f"[文件: {target.filename}]\n{summary}"

    return StructuredTool.from_function(
        coroutine=summarize_document,
        name="summarize_document",
        description=(
            "总结已上传的文档内容（PDF、Word、纯文本等）。\n"
            "参数说明：\n"
            "- query: (可选) 要总结的文件名或描述，用于定位具体文件\n"
            "- keyword: (可选) 关键词，如提供则生成围绕该关键词的聚焦摘要\n\n"
            "使用场景：当老师要求'总结这个文档'、'这个PDF讲了什么'、'帮我概括附件内容'、'围绕XX关键词总结'时使用。"
        ),
    )
