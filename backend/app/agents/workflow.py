import logging

from langgraph.graph import END, START, StateGraph

from app.agents.core.state import SystemState

logger = logging.getLogger(__name__)

# Node identifiers kept as constants for reuse and easier extension.
NODE_SUPERVISOR = "supervisor"
NODE_INTERVIEWER = "interviewer"
NODE_ARCHITECT = "architect"

# Routing constants
DEFAULT_ROUTE = NODE_INTERVIEWER

_compiled_graph = None


def _register_nodes(builder: StateGraph) -> None:
    """Attach all workflow nodes to the graph builder."""
    from app.agents.agents.ArchitectAgent.architect import architect_node
    from app.agents.agents.ChatAgent.interviewer import interviewer_node
    from app.agents.agents.SupervisorAgent.supervisor import supervisor_node

    builder.add_node(NODE_SUPERVISOR, supervisor_node)
    builder.add_node(NODE_INTERVIEWER, interviewer_node)
    builder.add_node(NODE_ARCHITECT, architect_node)


def _route_from_supervisor(state: SystemState):
    """Decide next node based on supervisor output.

    课件生成不再经过 LangGraph 执行：supervisor 路由到 "generate" 时只会
    在 state.messages 追加一条引导消息，然后图结束；真正的生成由前端点击
    "前往生成" 按钮触发 HTTP `/api/courseware/generate` 完成。
    """
    next_node = state.get("next_route", DEFAULT_ROUTE)
    if next_node in (NODE_INTERVIEWER, NODE_ARCHITECT):
        return next_node
    return END


def _register_edges(builder: StateGraph) -> None:
    builder.add_edge(START, NODE_SUPERVISOR)
    builder.add_conditional_edges(NODE_SUPERVISOR, _route_from_supervisor)
    builder.add_edge(NODE_INTERVIEWER, END)
    builder.add_edge(NODE_ARCHITECT, END)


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
