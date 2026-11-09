# TTS_router.py
import os
import re
import tempfile
from fastapi import APIRouter, Query, HTTPException, BackgroundTasks, Body, Depends
from fastapi.responses import FileResponse
import edge_tts

from app.config import settings
from app.services.auth_service import get_current_user

# 需要登录，避免被当作免费的公开 TTS 代理
router = APIRouter(prefix="/api/tts", tags=["TTS处理"], dependencies=[Depends(get_current_user)])

_VOICE_RE = re.compile(r"^[A-Za-z]{2,3}-[A-Za-z]{2,4}-[A-Za-z]+Neural$")
_RATE_RE = re.compile(r"^[+-]\d{1,3}%$")


def _validate(text: str, voice: str, rate: str) -> None:
    if len(text) > settings.TTS_MAX_CHARS:
        raise HTTPException(status_code=400, detail=f"文本过长，单次最多 {settings.TTS_MAX_CHARS} 字")
    if not _VOICE_RE.match(voice):
        raise HTTPException(status_code=400, detail="不支持的语音名称")
    if not _RATE_RE.match(rate):
        raise HTTPException(status_code=400, detail="语速格式应为 +0% / -10% 这类形式")


async def _synthesize(background_tasks: BackgroundTasks, text: str, voice: str, rate: str):
    _validate(text, voice, rate)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
        temp_path = tmp.name

    try:
        communicate = edge_tts.Communicate(text, voice, rate=rate)
        await communicate.save(temp_path)
        background_tasks.add_task(os.unlink, temp_path)
        return FileResponse(temp_path, media_type="audio/mpeg", filename="speech.mp3")
    except Exception as e:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise HTTPException(status_code=500, detail=f"语音合成失败: {str(e)}")


@router.get("")
@router.get("/")
async def tts_get(
    background_tasks: BackgroundTasks,
    text: str = Query(..., min_length=1),
    voice: str = Query("zh-CN-XiaoxiaoNeural"),
    rate: str = Query("+0%"),
):
    return await _synthesize(background_tasks, text, voice, rate)


@router.post("")
@router.post("/")
async def tts_post(
    background_tasks: BackgroundTasks,
    text: str = Body(..., embed=True, min_length=1),
    voice: str = Body("zh-CN-XiaoxiaoNeural", embed=True),
    rate: str = Body("+0%", embed=True),
):
    return await _synthesize(background_tasks, text, voice, rate)
