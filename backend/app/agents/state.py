from typing import TypedDict, Annotated, List, Dict, Any, Optional
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class TeacherIntent(TypedDict, total=False):
    """教师教学意图结构化表现形式"""
    topic: Optional[str]            # 主题
    audience: Optional[str]         # 授课对象/年级
    duration: Optional[str]         # 预计时长
    objectives: Optional[List[str]] # 教学目标
    key_points: Optional[List[str]] # 核心知识点
    style: Optional[str]            # 授课风格


class Blueprint(TypedDict, total=False):
    """生成的课件大纲指令集"""
    title: str
    structure: List[Dict[str, Any]] # 页面结构
    requirements: Dict[str, Any]    # 特殊要求(互动游戏等)


class SystemState(TypedDict):
    """
    LangGraph 多模态教学智能体核心状态总线
    """
    # 消息记录：保存多轮对话历史
    messages: Annotated[list[BaseMessage], add_messages]
    
    # 当前用户的最新输入文本
    current_input: str
    
    # 数据库对于的 Session ID，用于后续保存生成的课件到对应目录
    session_id: str
    
    # 抽取出的教师意图结构
    teacher_intent: TeacherIntent
    
    # RAG 或 多模态解析提取的参考上下文
    rag_context: str
    
    # 大纲设计 Agent 生成的构建蓝图
    blueprint: Blueprint
    
    # 需要生成的产物标记 (例如: ppt, doc, game)
    required_outputs: List[str]
    
    # 记录已生成文件的路径或状态
    generated_files: Dict[str, str]
    
    # Supervisor 路由决策（用于调试和追踪）
    _next_route: Optional[str]
