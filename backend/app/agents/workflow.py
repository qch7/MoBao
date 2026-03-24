import logging
from typing import List

from langgraph.graph import END, START, StateGraph

from app.agents.core.state import SystemState

logger = logging.getLogger(__name__)

# Node identifiers kept as constants for reuse and easier extension.
NODE_SUPERVISOR = "supervisor"
NODE_INTERVIEWER = "interviewer"
NODE_ARCHITECT = "architect"
NODE_PPT_GENERATOR = "ppt_generator"
NODE_DOC_GENERATOR = "doc_generator"

# Routing constants
DEFAULT_ROUTE = NODE_INTERVIEWER
ROUTE_GENERATE = "generate"
OUTPUT_PPT = "ppt"
OUTPUT_DOC = "doc"

_compiled_graph = None


def _register_nodes(builder: StateGraph) -> None:
    """Attach all workflow nodes to the graph builder."""
    from app.agents.agents.ArchitectAgent.architect import architect_node
    from app.agents.agents.GeneratorsAgent import doc_generator_node, ppt_generator_node
    from app.agents.agents.ChatAgent.interviewer import interviewer_node
    from app.agents.agents.SupervisorAgent.supervisor import supervisor_node

    builder.add_node(NODE_SUPERVISOR, supervisor_node)
    builder.add_node(NODE_INTERVIEWER, interviewer_node)
    builder.add_node(NODE_ARCHITECT, architect_node)
    builder.add_node(NODE_PPT_GENERATOR, ppt_generator_node)
    builder.add_node(NODE_DOC_GENERATOR, doc_generator_node)


def _route_from_supervisor(state: SystemState):
    """Decide next node(s) based on supervisor output without altering behavior."""
    next_node = state.get("next_route", DEFAULT_ROUTE)
    if next_node in (NODE_INTERVIEWER, NODE_ARCHITECT):
        return next_node

    if next_node == ROUTE_GENERATE:
        required: List[str] = state.get("required_outputs", [OUTPUT_PPT, OUTPUT_DOC])
        required = required or []
        targets = []
        if OUTPUT_PPT in required:
            targets.append(NODE_PPT_GENERATOR)
        if OUTPUT_DOC in required:
            targets.append(NODE_DOC_GENERATOR)
        return targets if targets else [END]

    return END


def _register_edges(builder: StateGraph) -> None:
    builder.add_edge(START, NODE_SUPERVISOR)
    builder.add_conditional_edges(NODE_SUPERVISOR, _route_from_supervisor)
    builder.add_edge(NODE_INTERVIEWER, END)
    builder.add_edge(NODE_ARCHITECT, END)
    builder.add_edge(NODE_PPT_GENERATOR, END)
    builder.add_edge(NODE_DOC_GENERATOR, END)


def _build_graph():
    builder = StateGraph(SystemState)
    _register_nodes(builder)
    _register_edges(builder)

    compiled = builder.compile()
    logger.info("LangGraph workflow compiled successfully")
    return compiled


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = _build_graph()
    return _compiled_graph
