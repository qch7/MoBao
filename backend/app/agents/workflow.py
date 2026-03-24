import logging

from langgraph.graph import END, START, StateGraph

from app.agents.core.state import SystemState

logger = logging.getLogger(__name__)

_compiled_graph = None


def _build_graph():
    from app.agents.nodes.architect_node import architect_node
    from app.agents.nodes.doc_generator_node import doc_generator_node
    from app.agents.nodes.interviewer_node import interviewer_node
    from app.agents.nodes.ppt_generator_node import ppt_generator_node
    from app.agents.nodes.supervisor_node import supervisor_node

    builder = StateGraph(SystemState)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("interviewer", interviewer_node)
    builder.add_node("architect", architect_node)
    builder.add_node("ppt_generator", ppt_generator_node)
    builder.add_node("doc_generator", doc_generator_node)

    def router(state: SystemState):
        next_node = state.get("next_route", "interviewer")
        if next_node in ("interviewer", "architect"):
            return next_node
        if next_node == "generate":
            required = state.get("required_outputs", ["ppt", "doc"])
            targets = []
            if "ppt" in required:
                targets.append("ppt_generator")
            if "doc" in required:
                targets.append("doc_generator")
            return targets if targets else [END]
        return END

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges("supervisor", router)
    builder.add_edge("interviewer", END)
    builder.add_edge("architect", END)
    builder.add_edge("ppt_generator", END)
    builder.add_edge("doc_generator", END)

    compiled = builder.compile()
    logger.info("LangGraph workflow compiled successfully")
    return compiled


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = _build_graph()
    return _compiled_graph
