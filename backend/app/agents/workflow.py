import os
from functools import partial
from dotenv import load_dotenv

from app.config import settings

# 加载环境变量
load_dotenv()

from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI

from app.agents.state import SystemState
from app.agents.supervisor import supervisor_node
from app.agents.interviewer import interviewer_node
from app.agents.rag_agent import rag_agent_node
from app.agents.architect import architect_node
from app.agents.generators import ppt_generator_node, doc_generator_node

# ========== 初始化 LLM ==========
# 这里直接读取全局配置（已切换为 GLM），不再硬编码特定模型名称
api_key = settings.LLM_API_KEY
llm = ChatOpenAI(
    temperature=settings.LLM_TEMPERATURE, 
    model_name=settings.LLM_MODEL, 
    api_key=api_key, 
    base_url=settings.LLM_BASE_URL
)

# ========== 构建 StateGraph ==========
builder = StateGraph(SystemState)

# 1. 注册 Nodes (节点)
# 注意：对于异步节点，使用 functools.partial 注入 llm 依赖
builder.add_node("supervisor", partial(supervisor_node, llm=llm))
builder.add_node("interviewer", partial(interviewer_node, llm=llm))
builder.add_node("rag_agent", rag_agent_node)
builder.add_node("architect", partial(architect_node, llm=llm))
builder.add_node("ppt_generator", ppt_generator_node)
builder.add_node("doc_generator", doc_generator_node)


# 2. 定义条件路由函数 (Conditional Edges)
def router(state: SystemState) -> str:
    """
    从 state 中读取 supervisor_node 返回的路由决策（避免重复调用 LLM）
    """
    next_node = state.get("_next_route", "interviewer")
    
    # 映射回 node name
    if next_node == "interviewer":
        return "interviewer"
    elif next_node == "rag_agent":
        return "rag_agent"
    elif next_node == "architect":
        return "architect"
    elif next_node == "finish":
        return END
    else:
        return END

# 3. 注册 Edges (边)
# 起点 -> Supervisor（必经节点） -> 根据 _next_route 字段路由
builder.add_edge(START, "supervisor")
builder.add_conditional_edges("supervisor", router)

# 每条支路处理完后，默认回到用户等待回复（即结束本次图的直接流转）
# 真实场景中可以通过 Checkpoint 保持持久化状态（Thread ID）响应轮次循环
builder.add_edge("interviewer", END)
builder.add_edge("rag_agent", END)

# Architect 设计完大纲后，直接 Fan-out 触发生成器集群
def route_generators(state: SystemState) -> list[str]:
    """
    接收 Architect 的产出，并行派发给多个生成器。
    返回的列表决定激活哪些并行节点。
    """
    required = state.get("required_outputs", ["ppt", "doc"])
    targets = []
    if "ppt" in required:
        targets.append("ppt_generator")
    if "doc" in required:
        targets.append("doc_generator")
    
    # 如果没有任何生成任务，返回空列表会自动流向 END
    return targets

builder.add_conditional_edges("architect", route_generators)

# 生成器完成后结束执行
builder.add_edge("ppt_generator", END)
builder.add_edge("doc_generator", END)

# ========== 编译 Graph ==========
# 如果需要记忆（Memory），可传入 SqliteSaver/MemorySaver 实例：checkpointer=memory
workflowApp = builder.compile()

def get_graph():
    return workflowApp
