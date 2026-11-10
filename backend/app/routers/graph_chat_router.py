"""基于 LangGraph 的全新多模态对话智能体 API"""
import logging

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import uuid
from app.entity import ChatRequest, ChatResponse, ChatSessionUpdateRequest
from app.entity.db import DBUser, DBChatSession, DBPersonalLibrary
from app.agents.services import graph_dialog_service, dialog_service
from app.services.auth_service import get_current_user
from app.database import get_db
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/agent/chat", tags=["多智能体分发交互"])

@router.post("/send")
async def send_graph_message(
    request: ChatRequest,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    发送对话消息给基于 LangGraph 的多智能体系统。
    系统自带 Supervisor 动态意图路由、自动多轮提问、自动RAG以及课件自动生成的图分发逻辑。
    """
    try:
        if getattr(settings, "ENABLE_STREAMING", False):
            if request.library_id and request.knowledge_source in ('personal', 'all'):
                library = await db.scalar(select(DBPersonalLibrary.id).where(
                    DBPersonalLibrary.id == request.library_id, DBPersonalLibrary.user_id == user.id,
                ))
                if library is None:
                    raise HTTPException(status_code=404, detail="知识库不存在")
            if request.session_id:
                try:
                    session_id = uuid.UUID(request.session_id)
                except ValueError:
                    raise HTTPException(status_code=400, detail="无效的会话 ID")
                owned = await db.scalar(select(DBChatSession.id).where(
                    DBChatSession.id == session_id, DBChatSession.user_id == user.id,
                ))
                if owned is None:
                    raise HTTPException(status_code=404, detail="会话不存在")
            return StreamingResponse(
                graph_dialog_service.stream_graph_chat(request, user_id=user.id),
                media_type="text/event-stream",
            )
        else:
            response = await graph_dialog_service.process_graph_chat(db, request, user_id=user.id)
            return response
    except HTTPException:
        raise
    except Exception as e:
        logger.error("多智能体系统处理失败", exc_info=True)
        raise HTTPException(status_code=500, detail=f"多智能体系统处理失败: {str(e)}")

# 此处重用现存逻辑来读取 DB，因为底层存取的表还是同一张表 (DBChatSession)
@router.get("/sessions")
async def list_sessions(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的对话会话列表"""
    return await dialog_service.list_sessions(db, user_id=user.id)


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取指定会话详情"""
    session = await dialog_service.get_session(db, session_id, user_id=user.id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session


@router.patch("/sessions/{session_id}")
async def update_session(
    session_id: str,
    request: ChatSessionUpdateRequest,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新会话（置顶/重命名）"""
    try:
        return await dialog_service.update_session(
            db,
            session_id,
            user_id=user.id,
            title=request.title,
            is_pinned=request.is_pinned,
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的会话ID")
    except LookupError:
        raise HTTPException(status_code=404, detail="会话不存在")


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除会话"""
    try:
        await dialog_service.delete_session(db, session_id, user_id=user.id)
        return {"message": "deleted"}
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的会话ID")
    except LookupError:
        raise HTTPException(status_code=404, detail="会话不存在")
