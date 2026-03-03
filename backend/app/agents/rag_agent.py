import logging
from langchain_core.messages import AIMessage

from app.agents.state import SystemState
from app.database import AsyncSessionLocal
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


async def rag_agent_node(state: SystemState) -> dict:
    """
    RAG & 多模态资料处理 Agent：调用真实的 pgvector RAG Service
    """
    input_text = state.get("current_input", "")
    
    context = ""
    try:
        # 如果用户输入存在查询需求
        if input_text:
            # 打开数据库会话
            async with AsyncSessionLocal() as db:
                context = await rag_service.get_augmented_context(db, input_text)
    except Exception as e:
        logger.error(f"RAG retrieval failed: {e}", exc_info=True)
        return {
            "messages": [AIMessage(content="抱歉，知识库检索时遇到了问题，请稍后再试。")],
            "error_occurred": True
        }
    
    if context:
        new_rag_context = state.get("rag_context", "") + "\n" + context
        return {
            "rag_context": new_rag_context,
            "messages": [AIMessage(content="好的，我已经阅读并提取了您上传资料中的相关内容作为知识库参考。")]
        }
    else:
        # 没有召回到上下文
        return {
            "messages": [AIMessage(content="抱歉，知识库中暂未找到与您需求相关的参考资料。")]
        }
