import logging

from app.agents.state import SystemState
from app.models.schemas import TeachingIntent
from app.services.ppt_generator import ppt_generator_service
from app.services.word_generator import word_generator_service

logger = logging.getLogger(__name__)


async def ppt_generator_node(state: SystemState) -> dict:
    """
    PPT 生成器：根据意图与上下文本生成物理 PPTX 文件
    """
    intent_dict = state.get("teacher_intent", {})
    intent = TeachingIntent(**intent_dict)
    session_id = state.get("session_id", "default_session")
    rag_context = state.get("rag_context", "")
    
    try:
        # 调用已经由旧逻辑搭建好的物理文件生成服务
        output_path = await ppt_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context
        )
        return {
            "generated_files": {"ppt": output_path}
        }
    except Exception as e:
        logger.error(f"PPT generation failed: {e}", exc_info=True)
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
