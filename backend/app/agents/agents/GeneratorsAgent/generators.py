import logging

from app.agents.core.state import SystemState
from app.entity.schemas import TeachingIntent
from app.agents.services.codex_ppt_generator import codex_ppt_generator_service
from app.agents.services.ppt_generator import ppt_generator_service
from app.agents.services.word_generator import word_generator_service
from app.agents.memory.memory_formatter import format_memory_context

logger = logging.getLogger(__name__)


def _build_enriched_rag_context(state: SystemState) -> str:
    """将 rag_context 与 memory_context 合并，为生成器提供更完整的上下文。"""
    rag_context = state.get("rag_context", "")
    memory_str = format_memory_context(state.get("memory_context"))
    if not memory_str:
        return rag_context
    parts = [p for p in (rag_context, memory_str) if p]
    return "\n\n".join(parts)


async def ppt_generator_node(state: SystemState) -> dict:
    """Generate PPT output, preferring the Codex pipeline and falling back to python-pptx."""
    intent_dict = state.get("teacher_intent", {})
    intent = TeachingIntent(**intent_dict)
    session_id = state.get("session_id", "default_session")
    rag_context = _build_enriched_rag_context(state)
    blueprint = state.get("blueprint", {})

    try:
        output_path = await codex_ppt_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context,
            blueprint=blueprint,
        )
        logger.info("Codex PPT generation succeeded: %s", output_path)
        return {"generated_files": {"ppt": output_path}}
    except Exception as codex_err:
        logger.warning(
            "Codex PPT generation failed, falling back to python-pptx. Error: %s",
            codex_err,
            exc_info=True,
        )

    try:
        output_path = await ppt_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context,
        )
        # generate() returns (path, outline); take only the path
        if isinstance(output_path, tuple):
            output_path = output_path[0]
        logger.info("Fallback PPT generation succeeded: %s", output_path)
        return {"generated_files": {"ppt": output_path}}
    except Exception as exc:
        logger.error("PPT generation failed (both Codex and fallback): %s", exc, exc_info=True)
        return {}


async def doc_generator_node(state: SystemState) -> dict:
    """Generate a Word teaching plan."""
    intent_dict = state.get("teacher_intent", {})
    intent = TeachingIntent(**intent_dict)
    session_id = state.get("session_id", "default_session")
    rag_context = _build_enriched_rag_context(state)

    try:
        output_path = await word_generator_service.generate(
            intent=intent,
            session_id=session_id,
            rag_context=rag_context,
        )
        # generate() returns (path, plan); take only the path
        if isinstance(output_path, tuple):
            output_path = output_path[0]
        logger.info("Word generation succeeded: %s", output_path)
        return {"generated_files": {"doc": output_path}}
    except Exception as exc:
        logger.error("Doc generation failed: %s", exc, exc_info=True)
        return {}


