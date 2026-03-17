from typing import TypedDict, Annotated, List, Dict, Any, Optional
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


def merge_dicts(existing: Dict[str, str], update: Dict[str, str]) -> Dict[str, str]:
    """自定义 reducer：合并字典而非覆盖，用于 generated_files 等并行写入场景"""
    merged = {**(existing or {}), **(update or {})}
    return merged


class Blueprint(TypedDict, total=False):
    """生成的课件大纲指令集"""
    title: str
    structure: List[Dict[str, Any]]  # 页面结构
    requirements: str                # 全局特殊要求或备注


class SystemState(TypedDict):
    """
    LangGraph 多模态教学智能体核心状态总线
    """
    # 消息记录：保存多轮对话历史
    messages: Annotated[list[BaseMessage], add_messages]
    
    # 当前用户的最新输入文本
    current_input: str
    
    # 数据库对应的 Session ID，用于后续保存生成的课件到对应目录
    session_id: str
    
    # 抽取出的教师意图结构（与 schemas.TeachingIntent 字段一致的 dict）
    teacher_intent: dict
    
    # RAG 或多模态解析提取的参考上下文
    rag_context: str
    
    # 大纲设计 Agent 生成的构建蓝图
    blueprint: Blueprint
    
    # 需要生成的产物标记 (例如: ppt, doc, game)
    required_outputs: List[str]
    
    # 记录已生成文件的路径或状态（使用 merge_dicts reducer 支持并行写入安全合并）
    generated_files: Annotated[Dict[str, str], merge_dicts]

    # 用户特定的各板块 LLM 配置 (为了在 agent 节点中动态实例化)
    llm_configs: Optional[Dict[str, Dict[str, Any]]]

    # Supervisor 路由决策
    next_route: Optional[str]

    # 错误标记（任意节点异常时置为 True）
    error_occurred: bool

    # 当前消息附带的文件 ID 列表（用于 Supervisor 判断是否需要走 RAG）
    file_ids: Optional[List[str]]


