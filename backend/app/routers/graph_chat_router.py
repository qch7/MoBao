"""基于 LangGraph 的全新多模态对话智能体 API"""
from tkinter import N
import logging
import asyncio
import json
from contextlib import suppress
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.entity import ChatRequest, ChatResponse, ChatSessionUpdateRequest
from app.entity.db import DBUser
from app.agents.services import chat, dialog_service,graph_dialog_service
from app.services.auth_service import get_current_user
from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/agent/chat", tags=["多智能体分发交互"])

@router.post("/send")
async def send_graph_message(
    request: ChatRequest,
    user: DBUser = Depends(get_current_user),
)->StreamingResponse:
    from app.database import AsyncSessionLocal
    
    queue: asyncio.Queue[bytes | None] = asyncio.Queue()

    async def on_chunk(chunk: str) -> None:
        await queue.put(_stream_payload_bytes({
            "type": "chunk",
            "delta": chunk
        }))

    async def produce() -> None:
        async with AsyncSessionLocal() as db:
            try:
                # ✅ 调用流式方法
                resp = await graph_dialog_service.process_graph_chat_stream(
                    db=db,
                    request=request,
                    user_id=user.id,
                    on_chunk=on_chunk
                )

                # ✅ 结束事件
                await queue.put(_stream_payload_bytes({
                    "type": "done",
                    "delta": resp.message,
                    **resp.model_dump()
                }))

            except Exception as e:
                await queue.put(_stream_payload_bytes({
                    "type": "error",
                    "delta": str(e)
                }))
            finally:
                await queue.put(None)

    producer_task = asyncio.create_task(produce())

    async def body():
        try:
            while True:
                payload = await queue.get()
                if payload is None:
                    break
                yield payload
        finally:
            if not producer_task.done():
                producer_task.cancel()
            with suppress(asyncio.CancelledError):
                await producer_task

    return StreamingResponse(
        body(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache"},
    )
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

import json  # 代码依赖json模块，必须导入

def _stream_payload_bytes(payload: dict[str, object]) -> bytes:
    """
    将字典 payload 转换为 【NDJSON格式】 的字节流
    格式规则：JSON字符串 + 换行符 + UTF-8编码
    :param payload: 待序列化的字典
    :return: 可直接用于网络传输的bytes
    """
    # 1. 序列化字典为JSON字符串（支持中文/特殊字符）
    # 2. 追加换行符 \n（流式传输分隔符）
    # 3. 编码为UTF-8字节流
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")