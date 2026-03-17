import logging
from sqlalchemy import select

from app.agents.state import SystemState
from app.database import AsyncSessionLocal
from app.services.rag_service import rag_service
from app.models.db import DBUploadedFile

logger = logging.getLogger(__name__)


async def rag_agent_node(state: SystemState) -> dict:
    """
    RAG & 多模态资料处理 Agent（内部节点，处理完后回到 Supervisor）：
    1. 根据 file_ids 读取用户上传文件的 extracted_content
    2. 基于用户输入在知识库中做向量检索
    两路结果合并写入 rag_context，不产生用户可见消息
    """
    input_text = state.get("current_input", "")
    file_ids = state.get("file_ids", [])

    file_context_parts = []
    kb_context = ""

    try:
        async with AsyncSessionLocal() as db:
            # ── 1. 读取上传文件的已解析内容 ──
            if file_ids:
                result = await db.execute(
                    select(DBUploadedFile).where(DBUploadedFile.id.in_(file_ids))
                )
                files = result.scalars().all()
                for f in files:
                    if f.extracted_content:
                        file_context_parts.append(
                            f"[附件: {f.filename}]\n{f.extracted_content}"
                        )
                logger.info(f"RAG agent: 读取了 {len(file_context_parts)} 个上传文件的内容")

            # ── 2. 知识库向量检索 ──
            if input_text:
                kb_context = await rag_service.get_augmented_context(db, input_text)

    except Exception as e:
        logger.error(f"RAG retrieval failed: {e}", exc_info=True)
        return {"error_occurred": True}

    # ── 合并两路上下文 ──
    context_sections = []
    if file_context_parts:
        context_sections.append("【上传文件内容】\n" + "\n\n".join(file_context_parts))
    if kb_context:
        context_sections.append("【知识库检索结果】\n" + kb_context)

    if context_sections:
        combined = "\n\n".join(context_sections)
        new_rag_context = state.get("rag_context", "") + "\n" + combined
        logger.info(f"RAG agent: 已合并 {len(context_sections)} 路上下文到 rag_context")
        return {"rag_context": new_rag_context}
    else:
        logger.info("RAG agent: 未找到相关参考资料")
        return {}


