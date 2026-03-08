import logging
from langchain_core.messages import AIMessage

from app.agents.state import SystemState
from app.database import AsyncSessionLocal
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


async def rag_agent_node(state: SystemState) -> dict:
    """
    RAG & 多模态资料处理 Agent：调用真实的 pgvector RAG Service

    注意：此节点使用独立 DB Session（AsyncSessionLocal），因为 LangGraph 的节点
    函数签名固定为 (state) -> dict，无法从外部注入请求级 Session。
    RAG 查询是只读操作，不涉及事务安全问题。
    """
    input_text = state.get("current_input", "")
    
    context = ""
    try:
        if input_text:
            async with AsyncSessionLocal() as db:
                context = await rag_service.get_augmented_context(db, input_text)
    except Exception as e:
        logger.error(f"RAG retrieval failed: {e}", exc_info=True)
        return {
            "messages": [AIMessage(content="抱歉，知识库检索时遇到了问题，请稍后再试。")],
            "error_occurred": True,
        }
    
    if context:
        new_rag_context = state.get("rag_context", "") + "\n" + context
        return {
            "rag_context": new_rag_context,
            "messages": [AIMessage(content="好的，我已经阅读并提取了您上传资料中的相关内容作为知识库参考。")],
        }
    else:
        return {
            "messages": [AIMessage(content="抱歉，知识库中暂未找到与您需求相关的参考资料。")],
        }
