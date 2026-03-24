import logging

from app.agents.core.state import SystemState
from app.models.schemas import TeachingIntent
from app.services.word_generator import word_generator_service

logger = logging.getLogger(__name__)


async def doc_generator_node(state: SystemState) -> dict:
    """Generate a Word teaching plan."""
    intent_dict = state.get("teacher_intent", {})
    intent = TeachingIntent(**intent_dict)
    session_id = state.get("session_id", "default_session")
    rag_context = state.get("rag_context", "")

    try:
        output_path = await word_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context,
        )
        logger.info("Word generation succeeded: %s", output_path)
        return {"generated_files": {"doc": output_path}}
    except Exception as exc:
        logger.error("Doc generation failed: %s", exc, exc_info=True)
        return {}
