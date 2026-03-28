# TTS_router.py
import os
import tempfile
from fastapi import APIRouter, Query, HTTPException, BackgroundTasks, Body
from fastapi.responses import FileResponse
import edge_tts

router = APIRouter(prefix="/api/tts", tags=["TTS处理"])


async def _synthesize(background_tasks: BackgroundTasks, text: str, voice: str, rate: str):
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
