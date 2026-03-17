"""对话交互 API"""
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import ChatRequest, ChatResponse, ChatSessionUpdateRequest
from app.models.db import DBUser
from app.services import dialog_service
from app.services.auth import get_current_user
from app.database import get_db

router = APIRouter(prefix="/api/chat", tags=["对话交互"])


@router.post("/send", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """发送对话消息"""
    try:
        response = await dialog_service.process_chat(db, request, user_id=user.id)
        return response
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
