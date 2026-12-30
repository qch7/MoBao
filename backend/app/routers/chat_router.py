"""对话交互 API（已弃用，内部转发至多智能体路由）"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.routers.path_ids import reject_malformed_ids
from app.entity import ChatRequest, ChatResponse, ChatSessionUpdateRequest
from app.entity.db import DBUser
from app.agents.services import graph_dialog_service, dialog_service
from app.services.auth_service import get_current_user
from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["对话交互（已弃用）"], dependencies=[Depends(reject_malformed_ids)])


@router.post("/send", response_model=ChatResponse, deprecated=True)
async def send_message(
    request: ChatRequest,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """发送对话消息（已弃用：内部转发至多智能体系统，请改用 /api/agent/chat/send）"""
    logger.warning(
        "[DEPRECATED] /api/chat/send 被调用，已自动转发至多智能体路由。"
        "请前端切换至 /api/agent/chat/send"
    )
    try:
        await graph_dialog_service.validate_chat_request(db, request, user.id)
        return await graph_dialog_service.process_graph_chat(request, user_id=user.id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"对话处理失败: {str(e)}")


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


@router.get("/sessions/{session_id}/intent")
async def get_intent(
    session_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取会话的教学意图"""
    session = await dialog_service.get_session(db, session_id, user_id=user.id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return session.teaching_intent
