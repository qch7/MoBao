import logging

from app.agents.state import SystemState
from app.database import AsyncSessionLocal
from app.services.rag_service import rag_service
from app.services.uploaded_file_context_service import load_uploaded_file_context

logger = logging.getLogger(__name__)


async def rag_agent_node(state: SystemState) -> dict:
    """
    Internal retrieval node.

    It merges uploaded-file text and knowledge-base retrieval into rag_context,
    then clears the current-turn file_ids so supervisor will not route here again.
    """
    input_text = state.get("current_input", "")
    file_ids = state.get("file_ids", [])

    file_context_parts: list[str] = []
    kb_context = ""

    try:
        async with AsyncSessionLocal() as db:
            if file_ids:
                file_context_parts = await load_uploaded_file_context(db, file_ids)
                logger.info(
                    "RAG agent: loaded extracted content from %s uploaded files",
                    len(file_context_parts),
                )

            if input_text:
                kb_context = await rag_service.get_augmented_context(db, input_text)

    except Exception as e:
        logger.error("RAG retrieval failed: %s", e, exc_info=True)
        return {"error_occurred": True, "file_ids": []}

    context_sections: list[str] = []
    if file_context_parts:
        context_sections.append("[上传文件内容]\n" + "\n\n".join(file_context_parts))
    if kb_context:
        context_sections.append("[知识库检索结果]\n" + kb_context)

    if context_sections:
        combined = "\n\n".join(context_sections)
        existing_context = state.get("rag_context", "")
        new_rag_context = (
            f"{existing_context}\n{combined}" if existing_context else combined
        )
        logger.info(
            "RAG agent: merged %s context sections into rag_context",
            len(context_sections),
        )
        return {"rag_context": new_rag_context, "file_ids": []}

    logger.info("RAG agent: no relevant reference context found")
    return {"file_ids": []}
