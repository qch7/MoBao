from typing import TypedDict, Annotated, List, Dict, Any, Optional

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


def merge_dicts(existing: Dict[str, str], update: Dict[str, str]) -> Dict[str, str]:
    merged = {**(existing or {}), **(update or {})}
    return merged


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
    required_outputs: List[str]
    generated_files: Annotated[Dict[str, str], merge_dicts]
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
