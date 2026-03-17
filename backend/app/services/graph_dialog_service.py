"""LangGraph 驱动的多智能体对话交互服务"""
import logging
import uuid as _uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from app.models import (
    ChatSession, ChatMessage, MessageRole,
    TeachingIntent, ChatRequest, ChatResponse
)
from app.models.db import DBChatSession, DBChatMessage
from app.services.dialog_service import get_or_create_session
from app.services.llm_service import get_active_llm_configs_for_user
from app.agents import get_graph

logger = logging.getLogger(__name__)

async def process_graph_chat(db: AsyncSession, request: ChatRequest, user_id: Optional[_uuid.UUID] = None) -> ChatResponse:
    """处理基于 LangGraph 的多角色对话请求"""
    session = await get_or_create_session(db, request.session_id, user_id=user_id)

    # 1. 存入用户的最新消息
    user_msg = DBChatMessage(
        session_id=session.id,
        role=MessageRole.USER.value,
        content=request.message,
        attachments=request.file_ids or [],
    )
    db.add(user_msg)
    await db.flush()

    # 更新会话更新时间（子表插入不会自动触发 onupdate）
    await db.execute(
        update(DBChatSession)
        .where(DBChatSession.id == session.id)
        .values(updated_at=datetime.now(timezone.utc))
    )

    # 2. 准备 LangGraph 初始 State
    result = await db.execute(
        select(DBChatMessage)
        .where(DBChatMessage.session_id == session.id)
        .order_by(DBChatMessage.created_at)
    )
    db_messages = result.scalars().all()

    langchain_messages = []
    all_file_ids = []
    for msg in db_messages:
        if msg.role == MessageRole.USER.value:
            langchain_messages.append(HumanMessage(content=msg.content))
        elif msg.role == MessageRole.ASSISTANT.value:
            langchain_messages.append(AIMessage(content=msg.content))
        else:
            langchain_messages.append(SystemMessage(content=msg.content))
        # 收集整个会话中所有消息的附件 file_id
        if msg.attachments:
            all_file_ids.extend(msg.attachments)

    # 获取用户专属的所有分板块 LLM 配置字典
    llm_configs = await get_active_llm_configs_for_user(user_id, db)

    # 构建初始状态 SystemState
    initial_state = {
        "messages": langchain_messages,
        "current_input": request.message,
        "session_id": str(session.id),
        "teacher_intent": session.teaching_intent or {},
        "rag_context": session.rag_context or "",
        "blueprint": session.blueprint or {},
        "required_outputs": ["ppt", "doc"],
        "generated_files": {},
        "llm_configs": llm_configs,
        "next_route": None,
        "error_occurred": False,
        "file_ids": all_file_ids,
    }

    # 3. 运行 LangGraph 智能总路线
    app_graph = get_graph()
    try:
        final_state = await app_graph.ainvoke(initial_state, {"recursion_limit": 10})
    except Exception as e:
        logger.error(f"LangGraph execution failed: {e}")
        raise

    # 4. 解析图计算完毕后的最终结果，并落库
    new_messages = final_state.get("messages", [])
    
    # 查找自图执行后新产生的系统回复
    latest_reply = ""
    # 由于 LangGraph 里我们追加了新的 AIMessage / Assistant Role 的 dict 信息
    # langchain core messages 处理时如果 append dict，可能会转成正确的 BaseMessage
    if new_messages:
        last_msg = new_messages[-1]
        if hasattr(last_msg, 'content'):
            latest_reply = last_msg.content
        elif isinstance(last_msg, dict):
            latest_reply = last_msg.get("content", "")

    if latest_reply:
        assistant_msg = DBChatMessage(
            session_id=session.id,
            role=MessageRole.ASSISTANT.value,
            content=latest_reply,
        )
        db.add(assistant_msg)

    # 更新会话的教学意图、RAG 上下文和蓝图（如果已被节点更新）
    new_intent_dict = final_state.get("teacher_intent", {})
    new_rag_context = final_state.get("rag_context", "")
    new_blueprint = final_state.get("blueprint", {})
    update_values = {}
    if new_intent_dict:
        update_values["teaching_intent"] = new_intent_dict
    if new_rag_context:
        update_values["rag_context"] = new_rag_context
    if new_blueprint:
        update_values["blueprint"] = new_blueprint
    if update_values:
        await db.execute(
            update(DBChatSession)
            .where(DBChatSession.id == session.id)
            .values(**update_values)
        )
    
    # 抽取出的 pydantic model 返回给前端
    intent_model = TeachingIntent(**new_intent_dict) if new_intent_dict else None

    # 判断生成的产物状态，触发 UI 动作提示
    suggested_actions = []
    if final_state.get("blueprint"):
        if "ppt" in final_state.get("generated_files", {}):
            suggested_actions.append("download_ppt")
        if "doc" in final_state.get("generated_files", {}):
            suggested_actions.append("download_doc")
    elif intent_model and intent_model.is_complete:
        suggested_actions.append("generate_ppt")

    return ChatResponse(
        session_id=str(session.id),
        message=latest_reply or "（系统处理中没有返回新的文本消息）",
        teaching_intent=intent_model,
        is_intent_complete=intent_model.is_complete if intent_model else False,
        suggested_actions=suggested_actions,
    )
