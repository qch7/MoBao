import logging

from app.agents.state import SystemState
from app.models.schemas import TeachingIntent
from app.services.codex_ppt_generator import codex_ppt_generator_service
from app.services.ppt_generator import ppt_generator_service
from app.services.word_generator import word_generator_service

logger = logging.getLogger(__name__)


async def ppt_generator_node(state: SystemState) -> dict:
    """
    PPT 生成器节点：优先使用 Codex CLI + pptxgenjs 生成，
    失败时 fallback 到 python-pptx 方案
    """
    intent_dict = state.get("teacher_intent", {})
    intent = TeachingIntent(**intent_dict)
    session_id = state.get("session_id", "default_session")
    rag_context = state.get("rag_context", "")
    blueprint = state.get("blueprint", {})
    
    # 优先尝试 Codex CLI 方案
    try:
        output_path = await codex_ppt_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context,
            blueprint=blueprint,
        )
        logger.info(f"Codex PPT generation succeeded: {output_path}")
        return {
            "generated_files": {"ppt": output_path}
        }
    except Exception as codex_err:
        import traceback
        err_detail = traceback.format_exc()
        logger.warning(f"Codex PPT generation failed, falling back to python-pptx. Error: {codex_err}\nTraceback: {err_detail}")
    
    # Fallback: 使用原 python-pptx 方案
    try:
        output_path = await ppt_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context,
        )
        return {
            "generated_files": {"ppt": output_path}
        }
    except Exception as e:
        logger.error(f"PPT generation failed (both Codex and fallback): {e}", exc_info=True)
        return {}


async def doc_generator_node(state: SystemState) -> dict:
    """
    教案生成器：生成详细 Word 文档
    """
    intent_dict = state.get("teacher_intent", {})
    intent = TeachingIntent(**intent_dict)
    session_id = state.get("session_id", "default_session")
    rag_context = state.get("rag_context", "")
    
    try:
        output_path = await word_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context
        )
        return {
            "generated_files": {"doc": output_path}
        }
    except Exception as e:
        logger.error(f"Doc generation failed: {e}", exc_info=True)
        return {}
