"""课件生成 API（PostgreSQL 持久化版）"""
import asyncio
import logging
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Optional
import uuid as _uuid
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.entity import GenerateRequest, ModifyRequest, CoursewareStatus, TeachingIntent
from app.entity.db import DBChatSession, DBCoursewareResult, DBUploadedFile, DBChatMessage, DBUser, DBOutputedFile
from app.agents.services.codex_ppt_generator import codex_ppt_generator_service
from app.agents.services.ppt_generator import ppt_generator_service
from app.agents.services.word_generator import word_generator_service
from app.agents.services.game_generator import game_generator_service
from app.agents.services.rag_service import rag_service
from app.services.auth_service import get_current_user
from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/courseware", tags=["课件生成"])

def _safe_getsize(path: str | None) -> int:
    if not path:
        return 0
    try:
        return os.path.getsize(path)
    except Exception:
        return 0


def _resolve_soffice_path() -> str | None:
    configured = os.getenv("SOFFICE_PATH")
    if configured and os.path.exists(configured):
        return configured

    discovered = shutil.which("soffice") or shutil.which("soffice.exe") or shutil.which("soffice.com")
    if discovered:
        return discovered

    common_windows_path = Path(r"C:\Program Files\LibreOffice\program\soffice.com")
    if common_windows_path.exists():
        return str(common_windows_path)

    return None


def _build_preview_pdf_path(source_path: str) -> Path:
    source = Path(source_path)
    return source.with_name(f"{source.stem}.preview.pdf")


def _convert_office_to_pdf(source_path: str) -> str:
    soffice_path = _resolve_soffice_path()
    if not soffice_path:
        raise RuntimeError("LibreOffice 未安装或未配置 SOFFICE_PATH，无法生成 PDF 预览")

    source = Path(source_path)
    if not source.exists():
        raise FileNotFoundError(f"源文件不存在: {source}")

    preview_pdf = _build_preview_pdf_path(source_path)
    if preview_pdf.exists() and preview_pdf.stat().st_mtime >= source.stat().st_mtime:
        return str(preview_pdf)

    with tempfile.TemporaryDirectory(prefix="courseware-preview-") as temp_dir:
        output_dir = Path(temp_dir)
        command = [
            soffice_path,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output_dir),
            str(source),
        ]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                "LibreOffice 转 PDF 失败: "
                f"{completed.stderr.strip() or completed.stdout.strip() or 'unknown error'}"
            )

        generated_pdf = output_dir / f"{source.stem}.pdf"
        if not generated_pdf.exists():
            raise RuntimeError("LibreOffice 转换已执行，但未找到输出的 PDF 文件")

        preview_pdf.parent.mkdir(parents=True, exist_ok=True)
        if preview_pdf.exists():
            preview_pdf.unlink()
        shutil.move(str(generated_pdf), str(preview_pdf))

    return str(preview_pdf)


async def _ensure_preview_pdf(source_path: str) -> str:
    return await asyncio.to_thread(_convert_office_to_pdf, source_path)


# ─── 内部工具函数 ────────────────────────────────────────────

async def _get_courseware(
    db: AsyncSession,
    courseware_id: str,
    user_id: _uuid.UUID,
) -> Optional[DBCoursewareResult]:
    """从数据库获取课件记录（带用户归属校验）"""
    result = await db.execute(
        select(DBCoursewareResult)
        .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
        .where(
            DBCoursewareResult.id == courseware_id,
            DBChatSession.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def _collect_context(
    db: AsyncSession,
    session: DBChatSession,
    intent: TeachingIntent,
) -> tuple[str, str]:
    """收集附件摘要 + RAG 检索上下文（generate 和 modify 共用）

    Returns:
        (reference_summary, rag_context)
    """
    # 1. 收集参考资料摘要
    reference_parts = []
    msg_result = await db.execute(
        select(DBChatMessage).where(DBChatMessage.session_id == session.id)
    )
    db_messages = msg_result.scalars().all()
    for msg in db_messages:
        if msg.attachments:
            for file_id in msg.attachments:
                file_result = await db.execute(
                    select(DBUploadedFile).where(DBUploadedFile.id == file_id)
                )
                uploaded = file_result.scalar_one_or_none()
                if uploaded and uploaded.extracted_content:
                    reference_parts.append(
                        f"[{uploaded.filename}] {uploaded.extracted_content[:1000]}"
                    )
    reference_summary = "\n\n".join(reference_parts) if reference_parts else ""

    # 2. RAG检索增强
    query = f"{intent.subject} {intent.topic} " + " ".join(intent.knowledge_points)
    rag_context = await rag_service.get_augmented_context(db, query)

    return reference_summary, rag_context


# ─── API 路由 ──────────────────────────────────────────────

@router.post("/generate")
async def generate_courseware(request: GenerateRequest, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """生成课件（PPT/Word/小游戏）"""
    # 获取会话和教学意图（带归属校验）
    result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == request.session_id,
            DBChatSession.user_id == user.id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    if not session.teaching_intent:
        raise HTTPException(status_code=400, detail="教学意图未确定，请先完成对话")

    intent = TeachingIntent(**session.teaching_intent)

    # 创建课件结果记录
    db_result = DBCoursewareResult(
        session_id=session.id,
        status=CoursewareStatus.GENERATING.value,
    )
    db.add(db_result)
    await db.flush()

    try:
        # 收集上下文（附件摘要 + RAG）
        reference_summary, rag_context = await _collect_context(db, session, intent)

        # 生成PPT（优先 Codex，fallback python-pptx）
        if request.generate_ppt:
            ppt_outline = None
            try:
                ppt_path = await codex_ppt_generator_service.generate(
                    intent=intent, 
                    session_id=str(session.id), 
                    reference_summary=reference_summary, 
                    rag_context=rag_context,
                    blueprint=session.blueprint,
                    enable_web_search=request.enable_web_search,
                    enable_ai_image=request.enable_ai_image,
                )
            except Exception as codex_err:
                logger.warning(f"Codex PPT 生成失败，回退到 python-pptx: {codex_err}")
                ppt_path, ppt_outline = await ppt_generator_service.generate(
                    intent, str(session.id), reference_summary, rag_context
                )
            db_result.ppt_path = ppt_path
            if ppt_outline is not None:
                db_result.ppt_outline = ppt_outline.model_dump()
            db.add(DBOutputedFile(
                user_id=user.id,
                session_id=session.id,
                courseware_id=db_result.id,
                kind="ppt",
                filename=os.path.basename(ppt_path),
                file_path=ppt_path,
                file_size=_safe_getsize(ppt_path),
            ))

        # 生成Word教案
        if request.generate_word:
            word_path, lesson_plan = await word_generator_service.generate(
                intent=intent, 
                session_id=str(session.id), 
                reference_summary=reference_summary, 
                rag_context=rag_context,
            )
            db_result.word_path = word_path
            if lesson_plan is not None:
                db_result.lesson_plan = lesson_plan.model_dump()
            db.add(DBOutputedFile(
                user_id=user.id,
                session_id=session.id,
                courseware_id=db_result.id,
                kind="word",
                filename=os.path.basename(word_path),
                file_path=word_path,
                file_size=_safe_getsize(word_path),
            ))

        # 生成互动游戏
        if request.generate_game:
            game_path = await game_generator_service.generate(
                intent, str(session.id), request.game_type
            )
            db_result.game_path = game_path
            db.add(DBOutputedFile(
                user_id=user.id,
                session_id=session.id,
                courseware_id=db_result.id,
                kind="game",
                filename=os.path.basename(game_path),
                file_path=game_path,
                file_size=_safe_getsize(game_path),
            ))

        db_result.status = CoursewareStatus.COMPLETED.value
        await db.flush()

        return {
            "id": str(db_result.id),
            "status": db_result.status,
            "ppt_path": db_result.ppt_path,
            "word_path": db_result.word_path,
            "game_path": db_result.game_path,
            "message": "课件生成成功！",
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"课件生成失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"课件生成失败: {str(e)}")


@router.get("/{courseware_id}")
async def get_courseware(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取课件生成结果"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result:
        raise HTTPException(status_code=404, detail="课件不存在")

    # 从关联会话中提取教学意图元数据
    session_result = await db.execute(
        select(DBChatSession).where(DBChatSession.id == db_result.session_id)
    )
    session = session_result.scalar_one_or_none()
    intent = (session.teaching_intent or {}) if session else {}

    return {
        "id": str(db_result.id),
        "session_id": str(db_result.session_id),
        "status": db_result.status,
        "ppt_path": db_result.ppt_path,
        "word_path": db_result.word_path,
        "game_path": db_result.game_path,
        "ppt_outline": db_result.ppt_outline,
        "lesson_plan": db_result.lesson_plan,
        "topic": intent.get("topic", ""),
        "grade_level": intent.get("grade_level", ""),
        "subject": intent.get("subject", ""),
        "created_at": db_result.created_at.isoformat(),
        "error_message": db_result.error_message,
    }


@router.get("/session/{session_id}")
async def get_courseware_by_session(session_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取与特定关联会话的最新一次生成的课件结果"""
    result = await db.execute(
        select(DBCoursewareResult)
        .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
        .where(
            DBChatSession.id == _uuid.UUID(session_id),
            DBChatSession.user_id == user.id,
        ).order_by(DBCoursewareResult.created_at.desc())
    )
    db_result = result.scalars().first()
    
    if not db_result:
        raise HTTPException(status_code=404, detail="未找到该会话关联的课件")

    return {
        "id": str(db_result.id),
        "session_id": str(db_result.session_id),
        "status": db_result.status,
        "ppt_path": db_result.ppt_path,
        "word_path": db_result.word_path,
        "game_path": db_result.game_path,
        "created_at": db_result.created_at.isoformat(),
    }


@router.get("/{courseware_id}/download/ppt")
async def download_ppt(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载PPT文件"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result or not db_result.ppt_path:
        raise HTTPException(status_code=404, detail="PPT文件不存在")
    filename = os.path.basename(db_result.ppt_path)
    return FileResponse(
        path=db_result.ppt_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )


@router.get("/{courseware_id}/preview/ppt-pdf")
async def preview_ppt_as_pdf(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """将 PPT 转为 PDF 后返回，供前端稳定预览"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result or not db_result.ppt_path:
        raise HTTPException(status_code=404, detail="PPT文件不存在")

    try:
        pdf_path = await _ensure_preview_pdf(db_result.ppt_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PPT文件不存在")
    except RuntimeError as exc:
        logger.error("PPT 预览 PDF 生成失败: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    filename = os.path.basename(pdf_path)
    return FileResponse(
        path=pdf_path,
        filename=filename,
        media_type="application/pdf",
    )


@router.get("/{courseware_id}/download/word")
async def download_word(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载Word文件"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result or not db_result.word_path:
        raise HTTPException(status_code=404, detail="Word文件不存在")
    filename = os.path.basename(db_result.word_path)
    return FileResponse(
        path=db_result.word_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@router.get("/{courseware_id}/download/game")
async def download_game(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载互动游戏HTML"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result or not db_result.game_path:
        raise HTTPException(status_code=404, detail="游戏文件不存在")
    filename = os.path.basename(db_result.game_path)
    return FileResponse(
        path=db_result.game_path,
        filename=filename,
        media_type="text/html",
    )


@router.get("/{courseware_id}/preview/game")
async def preview_game(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """预览互动游戏"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result or not db_result.game_path:
        raise HTTPException(status_code=404, detail="游戏文件不存在")
    with open(db_result.game_path, "r", encoding="utf-8") as f:
        content = f.read()
    return {"html": content}


@router.post("/modify")
async def modify_courseware(request: ModifyRequest, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """根据教师修改意见重新生成课件"""
    db_result = await _get_courseware(db, request.courseware_id, user.id)
    if not db_result:
        raise HTTPException(status_code=404, detail="课件不存在")

    # 获取关联的会话
    session_result = await db.execute(
        select(DBChatSession).where(DBChatSession.id == db_result.session_id)
    )
    session = session_result.scalar_one_or_none()
    if not session or not session.teaching_intent:
        raise HTTPException(status_code=400, detail="会话或意图不存在")

    # 将修改意见加入意图
    intent_data = dict(session.teaching_intent)
    intent_data["additional_notes"] = intent_data.get("additional_notes", "") + f"\n【修改意见】{request.modification}"
    intent = TeachingIntent(**intent_data)

    # 重建上下文（与首次生成一致）
    reference_summary, rag_context = await _collect_context(db, session, intent)

    try:
        # 重新生成PPT（优先 Codex，fallback python-pptx）
        if db_result.ppt_path:
            ppt_outline = None
            try:
                ppt_path = await codex_ppt_generator_service.generate(
                    intent=intent, 
                    session_id=str(db_result.session_id),
                    reference_summary=reference_summary,
                    rag_context=rag_context,
                    blueprint=session.blueprint,
                )
            except Exception as codex_err:
                logger.warning(f"Codex PPT 修改生成失败，回退: {codex_err}")
                ppt_path, ppt_outline = await ppt_generator_service.generate(
                    intent, str(db_result.session_id),
                    reference_summary=reference_summary,
                    rag_context=rag_context,
                )
            db_result.ppt_path = ppt_path
            if ppt_outline is not None:
                db_result.ppt_outline = ppt_outline.model_dump()
            db.add(DBOutputedFile(
                user_id=user.id,
                session_id=db_result.session_id,
                courseware_id=db_result.id,
                kind="ppt",
                filename=os.path.basename(ppt_path),
                file_path=ppt_path,
                file_size=_safe_getsize(ppt_path),
            ))

        # 重新生成Word
        if db_result.word_path:
            word_path, lesson_plan = await word_generator_service.generate(
                intent=intent, 
                session_id=str(db_result.session_id),
                reference_summary=reference_summary,
                rag_context=rag_context,
            )
            db_result.word_path = word_path
            if lesson_plan is not None:
                db_result.lesson_plan = lesson_plan.model_dump()
            db.add(DBOutputedFile(
                user_id=user.id,
                session_id=db_result.session_id,
                courseware_id=db_result.id,
                kind="word",
                filename=os.path.basename(word_path),
                file_path=word_path,
                file_size=_safe_getsize(word_path),
            ))

        await db.flush()

        return {
            "id": str(db_result.id),
            "status": "completed",
            "message": "课件已根据修改意见重新生成",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"修改失败: {str(e)}")
