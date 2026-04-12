from typing import TypedDict, Annotated, List, Dict, Any, Optional

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class Blueprint(TypedDict, total=False):
    title: str
    structure: List[Dict[str, Any]]
    requirements: str


class SystemState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    current_input: str
    session_id: str
    teacher_intent: dict
    rag_context: str
    blueprint: Blueprint
    llm_configs: Optional[Dict[str, Dict[str, Any]]]
    next_route: Optional[str]
    error_occurred: bool
    file_ids: Optional[List[str]]
    current_stage: str
    plan_steps: List[str]
    missing_fields: List[str]
    next_best_action: str
    user_confirmation_required: bool
    route_reason: str
    tool_summary: str
    tool_sources: List[str]
    # 预留：memory 模块注入的上下文（长期记忆摘要、用户偏好等）
    memory_context: Optional[Dict[str, Any]]
    # 当前激活的技能模式 (parent_comm / error_analysis / None)
    skill_mode: Optional[str]
