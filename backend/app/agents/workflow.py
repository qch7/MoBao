import logging
from functools import partial

from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI

from app.agents.state import SystemState

logger = logging.getLogger(__name__)

# ========== 懒加载缓存 ==========
_compiled_graph = None


def _build_graph():
    """构建并编译 LangGraph 工作流（仅在首次调用时执行）"""
    from app.config import settings
    from app.agents.supervisor import supervisor_node
    from app.agents.interviewer import interviewer_node
    from app.agents.rag_agent import rag_agent_node
    from app.agents.architect import architect_node
    from app.agents.generators import ppt_generator_node, doc_generator_node

    # 初始化 LLM
    llm = ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=settings.LLM_MODEL,
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
    )

    # 构建 StateGraph
    builder = StateGraph(SystemState)

    # 1. 注册节点
    builder.add_node("supervisor", partial(supervisor_node, llm=llm))
    builder.add_node("interviewer", partial(interviewer_node, llm=llm))
    builder.add_node("rag_agent", rag_agent_node)
    builder.add_node("architect", partial(architect_node, llm=llm))
    builder.add_node("ppt_generator", ppt_generator_node)
    builder.add_node("doc_generator", doc_generator_node)

    # 2. 条件路由：Supervisor → 下一个节点
    def router(state: SystemState) -> str:
        next_node = state.get("next_route", "interviewer")
        if next_node in ("interviewer", "rag_agent", "architect"):
            return next_node
        return END

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges("supervisor", router)

    # 各支路完成后结束
    builder.add_edge("interviewer", END)
    builder.add_edge("rag_agent", END)

    # Architect → 并行 fan-out 到生成器
    def route_generators(state: SystemState) -> list[str]:
        required = state.get("required_outputs", ["ppt", "doc"])
        targets = []
        if "ppt" in required:
            targets.append("ppt_generator")
        if "doc" in required:
            targets.append("doc_generator")
        # 空列表时必须显式走向 END，否则图会挂起
        return targets if targets else [END]

    builder.add_conditional_edges("architect", route_generators)
    builder.add_edge("ppt_generator", END)
    builder.add_edge("doc_generator", END)

    # 编译
    compiled = builder.compile()
    logger.info("LangGraph workflow compiled successfully")
    return compiled


def get_graph():
    """获取编译好的 LangGraph 工作流（懒加载 + 缓存）"""
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = _build_graph()
    return _compiled_graph
