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
from app.agents.services.editor_ppt_generator import editor_ppt_generator_service
from app.agents.services.memory_service import get_memory_context
from app.agents.memory.memory_formatter import format_memory_context
from app.services.auth_service import get_current_user
from app.database import get_db
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/courseware", tags=["课件生成"])

# ─── 常量与工具函数 ────────────────────────────────────────

EXTENSION_KIND_MAP = {
    ".pptx": "ppt", ".ppt": "ppt",
    ".docx": "word", ".doc": "word",
    ".html": "game", ".htm": "game",
    ".js": "script",
    ".png": "image", ".jpg": "image", ".jpeg": "image",
    ".txt": "text",
    ".pdf": "pdf",
}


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


def _infer_kind(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return EXTENSION_KIND_MAP.get(ext, "other")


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

    # 3. 记忆上下文（历史摘要 / 绑定身份卡 / 主动记忆 / 长期画像 / 近期对话）
    try:
        memory_context = await get_memory_context(
            session_id=str(session.id),
            include_summary=True,
            user_id=str(session.user_id),
        )
        memory_str = format_memory_context(memory_context)
        if memory_str:
            rag_context = "\n\n".join(p for p in (rag_context, memory_str) if p)
    except Exception as mem_err:
        logger.warning("加载记忆上下文失败，跳过记忆注入: %s", mem_err)

    return reference_summary, rag_context


async def _scan_and_register_outputs(
    db: AsyncSession,
    output_dir: str,
    user_id: _uuid.UUID,
    session_id: _uuid.UUID,
    courseware_id: _uuid.UUID,
    metadata_map: dict[str, dict] = None,
) -> list[DBOutputedFile]:
    """扫描 output_dir 下所有文件，为新增的文件创建 DBOutputedFile 记录。
    如果文件已在数据库中，则跳过（避免重复插入）。"""
    if metadata_map is None:
        metadata_map = {}

    dir_path = Path(output_dir)
    if not dir_path.is_dir():
        logger.warning("产出目录不存在，跳过扫描: %s", output_dir)
        return []

    # 先查出数据库中该课件已绑定的所有文件记录（用于同名更新）
    exist_result = await db.execute(
        select(DBOutputedFile)
        .where(DBOutputedFile.courseware_id == courseware_id)
    )
    existing_records: dict[str, DBOutputedFile] = {
        r.filename: r for r in exist_result.scalars().all()
    }

    registered: list[DBOutputedFile] = []
    added_count = 0
    updated_count = 0
    
    for file_path in sorted(dir_path.iterdir()):
        if not file_path.is_file():
            continue

        # 跳过预览用的 PDF 文件
        if file_path.name.endswith(".preview.pdf"):
            continue

        filename = file_path.name
        kind = _infer_kind(filename)
        meta = metadata_map.get(kind)
        
        # 同名文件已存在：更新 file_path / file_size / metadata
        if filename in existing_records:
            existing = existing_records[filename]
            existing.file_path = str(file_path)
            existing.file_size = _safe_getsize(str(file_path))
            if meta:
                existing.metadata_json = meta
            updated_count += 1
            continue

        # 新文件

        record = DBOutputedFile(
            user_id=user_id,
            session_id=session_id,
            courseware_id=courseware_id,
            kind=kind,
            filename=filename,
            file_path=str(file_path),
            file_size=_safe_getsize(str(file_path)),
            metadata_json=meta,
        )
        db.add(record)
        registered.append(record)
        added_count += 1

    if added_count > 0 or updated_count > 0:
        await db.flush()
        logger.info(
            "动态扫描目录 %s，新增 %d 个文件，更新 %d 个已有文件",
            output_dir, added_count, updated_count,
        )

    # 查出合并后的全量列表并返回
    final_result = await db.execute(
        select(DBOutputedFile)
        .where(DBOutputedFile.courseware_id == courseware_id)
        .order_by(DBOutputedFile.created_at.desc())
    )
    return list(final_result.scalars().all())


def _serialize_output_file(f: DBOutputedFile) -> dict:
    return {
        "id": str(f.id),
        "kind": f.kind,
        "filename": f.filename,
        "file_size": f.file_size,
        "metadata": f.metadata_json,
        "created_at": f.created_at.isoformat() if f.created_at else None,
    }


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

    # 用于收集结构化元数据，后续附加到文件记录中
    metadata_map: dict[str, dict] = {}

    try:
        # 收集上下文（附件摘要 + RAG）
        reference_summary, rag_context = await _collect_context(db, session, intent)

        # 生成PPT（优先 Codex，fallback python-pptx）
        if request.generate_ppt:
            ppt_outline = None
            try:
                _codex_pptx, _codex_js = await codex_ppt_generator_service.generate(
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
                _, ppt_outline = await ppt_generator_service.generate(
                    intent, str(session.id), reference_summary, rag_context
                )
            if ppt_outline is not None:
                metadata_map["ppt"] = ppt_outline.model_dump()

        # 生成Word教案
        if request.generate_word:
            _, lesson_plan = await word_generator_service.generate(
                intent=intent, 
                session_id=str(session.id), 
                reference_summary=reference_summary, 
                rag_context=rag_context,
            )
            if lesson_plan is not None:
                metadata_map["word"] = lesson_plan.model_dump()

        # 生成互动游戏
        if request.generate_game:
            await game_generator_service.generate(
                intent, str(session.id), request.game_type
            )

        # 扫描产出目录，批量入库
        output_dir = os.path.join(settings.OUTPUT_DIR, str(session.id))
        files = await _scan_and_register_outputs(
            db=db,
            output_dir=output_dir,
            user_id=user.id,
            session_id=session.id,
            courseware_id=db_result.id,
            metadata_map=metadata_map,
        )

        from app.entity.db import DBCoursewareVersion
        version_exists = await db.execute(select(DBCoursewareVersion).where(DBCoursewareVersion.session_id == session.id))
        if not version_exists.scalars().first():
            js_file = next((f for f in files if f.kind == 'script'), None)
            ppt_file = next((f for f in files if f.kind == 'ppt'), None)
            word_file = next((f for f in files if f.kind == 'word'), None)
            
            if js_file or ppt_file or word_file:
                v0 = DBCoursewareVersion(
                    session_id=session.id,
                    courseware_id=db_result.id,
                    parent_version_id=None,
                    version_num=0,
                    js_file_path=js_file.file_path if js_file else None,
                    pptx_file_path=ppt_file.file_path if ppt_file else None,
                    word_file_path=word_file.file_path if word_file else None,
                    user_prompt="原始生成(初始版本)"
                )
                db.add(v0)

        db_result.status = CoursewareStatus.COMPLETED.value
        await db.flush()

        return {
            "id": str(db_result.id),
            "status": db_result.status,
            "files": [_serialize_output_file(f) for f in files],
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

    # 只查已注册的文件（不再扫描目录，避免跨 courseware 污染）
    files_result = await db.execute(
        select(DBOutputedFile)
        .where(DBOutputedFile.courseware_id == db_result.id)
        .order_by(DBOutputedFile.created_at.desc())
    )
    files = list(files_result.scalars().all())

    return {
        "id": str(db_result.id),
        "session_id": str(db_result.session_id),
        "status": db_result.status,
        "files": [_serialize_output_file(f) for f in files],
        "topic": intent.get("topic", ""),
        "grade_level": intent.get("grade_level", ""),
        "subject": intent.get("subject", ""),
        "created_at": db_result.created_at.isoformat(),
        "error_message": db_result.error_message,
    }


@router.get("/session/{session_id}")
async def get_courseware_by_session(session_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取与特定关联会话的最新一次生成的课件结果（兼容通过多智能体在后台生成文件的场景）"""
    result = await db.execute(
        select(DBCoursewareResult)
        .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
        .where(
            DBChatSession.id == _uuid.UUID(session_id),
            DBChatSession.user_id == user.id,
        ).order_by(DBCoursewareResult.created_at.desc())
    )
    db_result = result.scalars().first()
    
    output_dir = os.path.join(settings.OUTPUT_DIR, str(session_id))
    dir_path = Path(output_dir)
    has_files = dir_path.is_dir() and any(f.is_file() for f in dir_path.iterdir())
    
    if not db_result:
        if not has_files:
            raise HTTPException(status_code=404, detail="未找到该会话关联的课件")
        
        # 智能体可能绕过了/generate接口直接写入了文件，我们需要为其懒加载一个 CoursewareResult
        session_exec = await db.execute(
            select(DBChatSession).where(
                DBChatSession.id == _uuid.UUID(session_id),
                DBChatSession.user_id == user.id,
            )
        )
        chat_session = session_exec.scalar_one_or_none()
        if not chat_session:
            raise HTTPException(status_code=404, detail="会话不存在")
            
        db_result = DBCoursewareResult(
            session_id=chat_session.id,
            status=CoursewareStatus.COMPLETED.value
        )
        db.add(db_result)
        await db.flush()

        # 仅在懒加载创建记录时做一次初始化扫描
        # ℹ️ 已知局限：若目录里混有多次离线生成的产物，它们会被全部归属到这个全新课件。
        # 这是“智能体绕过/generate直接写文件”场景的已知不精确行为，仅作为最后兜底。
        files = await _scan_and_register_outputs(
            db=db,
            output_dir=output_dir,
            user_id=user.id,
            session_id=db_result.session_id,
            courseware_id=db_result.id,
        )
        await db.commit()
    else:
        # 非懒加载路径：只查已注册的文件（不扫描目录）
        files_result = await db.execute(
            select(DBOutputedFile)
            .where(DBOutputedFile.courseware_id == db_result.id)
            .order_by(DBOutputedFile.created_at.desc())
        )
        files = list(files_result.scalars().all())

    return {
        "id": str(db_result.id),
        "session_id": str(db_result.session_id),
        "status": db_result.status,
        "files": [_serialize_output_file(f) for f in files],
        "created_at": db_result.created_at.isoformat(),
    }


@router.get("/{courseware_id}/files")
async def list_courseware_files(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """列出某次课件生成的所有产出文件"""
    db_result = await _get_courseware(db, courseware_id, user.id)
    if not db_result:
        raise HTTPException(status_code=404, detail="课件不存在")

    files_result = await db.execute(
        select(DBOutputedFile)
        .where(DBOutputedFile.courseware_id == db_result.id)
        .order_by(DBOutputedFile.created_at.desc())
    )
    files = files_result.scalars().all()
    return [_serialize_output_file(f) for f in files]


@router.get("/session/{session_id}/versions")
async def list_courseware_versions(session_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """获取与某个会话关联的所有修改版本列表"""
    from app.entity.db import DBCoursewareVersion
    
    # 鉴权
    session_result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == _uuid.UUID(session_id),
            DBChatSession.user_id == user.id,
        )
    )
    if not session_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="会话不存在")

    versions_result = await db.execute(
        select(DBCoursewareVersion)
        .where(DBCoursewareVersion.session_id == _uuid.UUID(session_id))
        .order_by(DBCoursewareVersion.version_num.asc())
    )
    
    versions = versions_result.scalars().all()
    
    # 辅助函数：按 file_path 反查 file_id（仅当存储的 file_id 为空时回退）
    async def _resolve_file_id_fallback(file_path: str, sid: _uuid.UUID) -> str | None:
        if not file_path:
            return None
        r = await db.execute(
            select(DBOutputedFile.id).where(
                DBOutputedFile.file_path == file_path,
                DBOutputedFile.session_id == sid,
            )
        )
        fid = r.scalars().first()
        return str(fid) if fid else None

    result = []
    sid = _uuid.UUID(session_id)
    for v in versions:
        # 优先用存储的 file_id，旧数据回退到运行时反查
        ppt_fid = str(v.ppt_file_id) if v.ppt_file_id else await _resolve_file_id_fallback(v.pptx_file_path, sid)
        js_fid = str(v.js_file_id) if v.js_file_id else await _resolve_file_id_fallback(v.js_file_path, sid)
        word_fid = str(v.word_file_id) if v.word_file_id else await _resolve_file_id_fallback(v.word_file_path, sid)
        result.append({
            "id": str(v.id),
            "session_id": str(v.session_id),
            "version_num": v.version_num,
            "parent_version_id": str(v.parent_version_id) if v.parent_version_id else None,
            "user_prompt": v.user_prompt,
            "pptx_file_path": v.pptx_file_path,
            "js_file_path": v.js_file_path,
            "word_file_path": v.word_file_path,
            "ppt_file_id": ppt_fid,
            "js_file_id": js_fid,
            "word_file_id": word_fid,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        })
        
    return result


# ─── 通用文件下载 / 预览 ───────────────────────────────────

async def _get_output_file(
    db: AsyncSession,
    file_id: str,
    user_id: _uuid.UUID,
) -> DBOutputedFile:
    """获取产出文件记录（带用户归属校验）"""
    result = await db.execute(
        select(DBOutputedFile).where(
            DBOutputedFile.id == file_id,
            DBOutputedFile.user_id == user_id,
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="文件不存在")
    if not os.path.exists(record.file_path):
        raise HTTPException(status_code=404, detail="文件已被删除或不可用")
    return record


@router.get("/files/{file_id}/download")
async def download_file(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """通用文件下载"""
    record = await _get_output_file(db, file_id, user.id)

    media_types = {
        "ppt": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "game": "text/html",
        "pdf": "application/pdf",
        "image": "image/png",
    }
    media_type = media_types.get(record.kind, "application/octet-stream")

    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type=media_type,
    )


@router.get("/files/{file_id}/preview")
async def preview_file(file_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """通用文件预览

    - PPT: 转 PDF 返回
    - Word: 返回文件 blob
    - HTML (game): 返回 { html: ... } JSON
    - 其他: 直接返回文件
    """
    record = await _get_output_file(db, file_id, user.id)

    # PPT → 转 PDF 预览
    if record.kind == "ppt":
        try:
            pdf_path = await _ensure_preview_pdf(record.file_path)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="PPT文件不存在")
        except RuntimeError as exc:
            logger.error("PPT 预览 PDF 生成失败: %s", exc)
            raise HTTPException(status_code=500, detail=str(exc))
        return FileResponse(
            path=pdf_path,
            filename=os.path.basename(pdf_path),
            media_type="application/pdf",
        )

    # Game (HTML) → 返回 JSON 嵌入内容
    if record.kind == "game":
        with open(record.file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return {"html": content}

    # Word / 其他 → 直接返回文件
    media_types = {
        "word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf",
        "image": "image/png",
    }
    media_type = media_types.get(record.kind, "application/octet-stream")
    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type=media_type,
    )


# ─── 兼容旧端点（逐步废弃） ────────────────────────────────

async def _find_file_by_kind(
    db: AsyncSession,
    courseware_id: str,
    user_id: _uuid.UUID,
    kind: str,
) -> DBOutputedFile:
    """按 kind 查找课件关联的产出文件"""
    db_result = await _get_courseware(db, courseware_id, user_id)
    if not db_result:
        raise HTTPException(status_code=404, detail="课件不存在")

    file_result = await db.execute(
        select(DBOutputedFile).where(
            DBOutputedFile.courseware_id == db_result.id,
            DBOutputedFile.kind == kind,
        ).order_by(DBOutputedFile.created_at.desc())
    )
    record = file_result.scalars().first()
    if not record or not os.path.exists(record.file_path):
        raise HTTPException(status_code=404, detail=f"{kind.upper()} 文件不存在")
    return record


@router.get("/{courseware_id}/download/ppt")
async def download_ppt(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载PPT文件（兼容旧接口）"""
    record = await _find_file_by_kind(db, courseware_id, user.id, "ppt")
    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )


@router.get("/{courseware_id}/preview/ppt-pdf")
async def preview_ppt_as_pdf(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """将 PPT 转为 PDF 后返回（兼容旧接口）"""
    record = await _find_file_by_kind(db, courseware_id, user.id, "ppt")
    try:
        pdf_path = await _ensure_preview_pdf(record.file_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PPT文件不存在")
    except RuntimeError as exc:
        logger.error("PPT 预览 PDF 生成失败: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    return FileResponse(
        path=pdf_path,
        filename=os.path.basename(pdf_path),
        media_type="application/pdf",
    )


@router.get("/{courseware_id}/download/word")
async def download_word(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载Word文件（兼容旧接口）"""
    record = await _find_file_by_kind(db, courseware_id, user.id, "word")
    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@router.get("/{courseware_id}/download/game")
async def download_game(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """下载互动游戏HTML（兼容旧接口）"""
    record = await _find_file_by_kind(db, courseware_id, user.id, "game")
    return FileResponse(
        path=record.file_path,
        filename=record.filename,
        media_type="text/html",
    )


@router.get("/{courseware_id}/preview/game")
async def preview_game(courseware_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """预览互动游戏（兼容旧接口）"""
    record = await _find_file_by_kind(db, courseware_id, user.id, "game")
    with open(record.file_path, "r", encoding="utf-8") as f:
        content = f.read()
    return {"html": content}


# ─── 修改重新生成 ──────────────────────────────────────────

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

    # 查询该课件已有的文件类型，用于决定重新生成哪些
    existing_files_result = await db.execute(
        select(DBOutputedFile.kind)
        .where(DBOutputedFile.courseware_id == db_result.id)
    )
    existing_kinds = set(existing_files_result.scalars().all())

    metadata_map: dict[str, dict] = {}

    try:
        generated_paths: list[str] = []  # 收集本次生成的文件路径

        # 重新生成PPT
        if "ppt" in existing_kinds:
            ppt_outline = None
            try:
                ppt_path, js_path = await codex_ppt_generator_service.generate(
                    intent=intent, 
                    session_id=str(db_result.session_id),
                    reference_summary=reference_summary,
                    rag_context=rag_context,
                    blueprint=session.blueprint,
                )
                generated_paths.append(ppt_path)
                if js_path:
                    generated_paths.append(js_path)
            except Exception as codex_err:
                logger.warning(f"Codex PPT 修改生成失败，回退: {codex_err}")
                ppt_path, ppt_outline = await ppt_generator_service.generate(
                    intent, str(db_result.session_id),
                    reference_summary=reference_summary,
                    rag_context=rag_context,
                )
                generated_paths.append(ppt_path)
            if ppt_outline is not None:
                metadata_map["ppt"] = ppt_outline.model_dump()

        # 重新生成Word
        if "word" in existing_kinds:
            word_path, lesson_plan = await word_generator_service.generate(
                intent=intent, 
                session_id=str(db_result.session_id),
                reference_summary=reference_summary,
                rag_context=rag_context,
            )
            generated_paths.append(word_path)
            if lesson_plan is not None:
                metadata_map["word"] = lesson_plan.model_dump()

        # 只注册本次生成器返回的文件（不扫描目录）
        async def _register_single_file(fpath: str, kind: str, meta=None):
            if not fpath or not os.path.exists(fpath):
                return None
            exist_check = await db.execute(
                select(DBOutputedFile).where(
                    DBOutputedFile.file_path == fpath,
                    DBOutputedFile.courseware_id == db_result.id,
                )
            )
            existing = exist_check.scalar_one_or_none()
            if existing:
                return existing
            record = DBOutputedFile(
                user_id=user.id,
                session_id=db_result.session_id,
                courseware_id=db_result.id,
                kind=kind,
                filename=os.path.basename(fpath),
                file_path=fpath,
                file_size=_safe_getsize(fpath),
                metadata_json=meta,
            )
            db.add(record)
            await db.flush()
            return record

        for gpath in generated_paths:
            kind = _infer_kind(os.path.basename(gpath))
            await _register_single_file(gpath, kind, metadata_map.get(kind))

        # 查出已注册文件用于构建版本记录
        all_files_result = await db.execute(
            select(DBOutputedFile)
            .where(DBOutputedFile.courseware_id == db_result.id)
            .order_by(DBOutputedFile.created_at.desc())
        )
        files = list(all_files_result.scalars().all())

        from app.entity.db import DBCoursewareVersion
        version_result = await db.execute(
            select(DBCoursewareVersion)
            .where(DBCoursewareVersion.session_id == db_result.session_id)
            .order_by(DBCoursewareVersion.version_num.desc())
        )
        parent_version = version_result.scalars().first()
        
        js_file = next((f for f in files if f.kind == 'script'), None)
        ppt_file = next((f for f in files if f.kind == 'ppt'), None)
        word_file = next((f for f in files if f.kind == 'word'), None)
        
        if js_file or ppt_file or word_file:
            next_version_num = (parent_version.version_num + 1) if parent_version else 0
            new_version = DBCoursewareVersion(
                session_id=db_result.session_id,
                courseware_id=db_result.id,
                parent_version_id=parent_version.id if parent_version else None,
                version_num=next_version_num,
                js_file_path=js_file.file_path if js_file else (parent_version.js_file_path if parent_version else None),
                pptx_file_path=ppt_file.file_path if ppt_file else (parent_version.pptx_file_path if parent_version else None),
                word_file_path=word_file.file_path if word_file else (parent_version.word_file_path if parent_version else None),
                ppt_file_id=ppt_file.id if ppt_file else (parent_version.ppt_file_id if parent_version else None),
                word_file_id=word_file.id if word_file else (parent_version.word_file_id if parent_version else None),
                js_file_id=js_file.id if js_file else (parent_version.js_file_id if parent_version else None),
                user_prompt=request.modification
            )
            db.add(new_version)

        await db.flush()

        return {
            "id": str(db_result.id),
            "status": "completed",
            "files": [_serialize_output_file(f) for f in files],
            "message": "课件已根据修改意见重新生成",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"修改失败: {str(e)}")


@router.post("/edit")
async def edit_courseware_via_patch(request: ModifyRequest, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """基于补丁机制对已有课件脚本进行对话式修改"""
    from app.entity.db import DBCoursewareVersion
    
    # 1. 查找依赖项：session 和 最初始的 script 文件
    session_result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == request.session_id,
            DBChatSession.user_id == user.id
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    # 找到最近的一个版本（校验归属：必须属于当前会话）
    if request.target_version_id:
        version_result = await db.execute(
            select(DBCoursewareVersion).where(
                DBCoursewareVersion.id == request.target_version_id,
                DBCoursewareVersion.session_id == session.id,
            )
        )
        parent_version = version_result.scalar_one_or_none()
        if not parent_version:
            raise HTTPException(status_code=403, detail="目标版本不存在或不属于当前会话")
    else:
        version_result = await db.execute(
            select(DBCoursewareVersion)
            .where(DBCoursewareVersion.session_id == session.id)
            .order_by(DBCoursewareVersion.version_num.desc())
        )
        parent_version = version_result.scalars().first()

    js_file_path = parent_version.js_file_path if parent_version else None
    pptx_file_path = parent_version.pptx_file_path if parent_version else None
    word_file_path = parent_version.word_file_path if parent_version else None
    parent_version_id = parent_version.id if parent_version else None
    next_version_num = (parent_version.version_num + 1) if parent_version else 1
    
    metadata_map = {}

    if request.target_kind == "ppt":
        if not js_file_path:
            # Fallback
            script_file_result = await db.execute(
                select(DBOutputedFile).where(
                    DBOutputedFile.session_id == session.id,
                    DBOutputedFile.kind == "script"
                ).order_by(DBOutputedFile.created_at.desc())
            )
            script_file = script_file_result.scalars().first()
            if not script_file:
                raise HTTPException(status_code=404, detail="找不到原生成PPT脚本，无法进行基于对话的修改，请先重新生成。")
            js_file_path = script_file.file_path

        if not os.path.exists(js_file_path):
            raise HTTPException(status_code=404, detail="PPT脚本文件在系统中已丢失")

        try:
            new_pptx, new_js = await editor_ppt_generator_service.generate_edit(
                session_id=str(session.id),
                original_js_path=js_file_path,
                user_prompt=request.modification,
            )
            js_file_path = new_js
            pptx_file_path = new_pptx
        except Exception as e:
            logger.error(f"PPT修补编辑生成失败: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"PPT修补编辑生成失败: {str(e)}")

    elif request.target_kind == "word":
        if not word_file_path:
            # Fallback
            word_file_result = await db.execute(
                select(DBOutputedFile).where(
                    DBOutputedFile.session_id == session.id,
                    DBOutputedFile.kind == "word"
                ).order_by(DBOutputedFile.created_at.desc())
            )
            word_file = word_file_result.scalars().first()
            if not word_file:
                raise HTTPException(status_code=404, detail="找不到原Word教案，无法进行基于对话的修改，请先重新生成。")
            word_file_path = word_file.file_path
            
        # Get metadata JSON for this word（加 user_id + session_id 约束防止跨会话误取）
        word_record_result = await db.execute(
            select(DBOutputedFile).where(
                DBOutputedFile.file_path == word_file_path,
                DBOutputedFile.user_id == user.id,
                DBOutputedFile.session_id == session.id,
            )
        )
        word_record = word_record_result.scalars().first()
        if not word_record or not word_record.metadata_json:
            raise HTTPException(status_code=404, detail="未找到原始Word教案的大纲数据，无法修改。")
            
        try:
            from app.agents.services.word_generator import word_generator_service
            new_word_path, new_plan = await word_generator_service.generate_edit(
                session_id=str(session.id),
                original_metadata_json=word_record.metadata_json,
                user_prompt=request.modification,
            )
            word_file_path = new_word_path
            metadata_map["word"] = new_plan.model_dump()
        except Exception as e:
            logger.error(f"Word重写编辑生成失败: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Word重写编辑生成失败: {str(e)}")
    else:
        raise HTTPException(status_code=400, detail="不支持的修改目标类型。")

    # courseware_id 校验与兜底
    effective_courseware_id = None
    if request.courseware_id:
        # 校验 courseware_id 属于当前会话/当前用户
        cw_check = await db.execute(
            select(DBCoursewareResult)
            .join(DBChatSession, DBCoursewareResult.session_id == DBChatSession.id)
            .where(
                DBCoursewareResult.id == _uuid.UUID(request.courseware_id),
                DBChatSession.id == session.id,
                DBChatSession.user_id == user.id,
            )
        )
        cw_record = cw_check.scalar_one_or_none()
        if not cw_record:
            raise HTTPException(status_code=403, detail="课件不存在或不属于当前会话")
        effective_courseware_id = cw_record.id
    else:
        cw_result = await db.execute(
            select(DBCoursewareResult)
            .where(DBCoursewareResult.session_id == session.id)
            .order_by(DBCoursewareResult.created_at.desc())
        )
        latest_cw = cw_result.scalars().first()
        if not latest_cw:
            raise HTTPException(status_code=400, detail="当前会话尚未生成课件，无法编辑。")
        effective_courseware_id = latest_cw.id

    # 3. 注册新文件（按路径单独注册，不扫全目录）
    async def _register_single_file(fpath: str, kind: str, meta=None):
        """Register a single output file if not already registered."""
        if not fpath or not os.path.exists(fpath):
            return None
        exist_check = await db.execute(
            select(DBOutputedFile).where(
                DBOutputedFile.file_path == fpath,
                DBOutputedFile.courseware_id == effective_courseware_id,
            )
        )
        existing = exist_check.scalar_one_or_none()
        if existing:
            return existing
        record = DBOutputedFile(
            user_id=user.id,
            session_id=session.id,
            courseware_id=effective_courseware_id,
            kind=kind,
            filename=os.path.basename(fpath),
            file_path=fpath,
            file_size=_safe_getsize(fpath),
            metadata_json=meta,
        )
        db.add(record)
        await db.flush()
        return record

    ppt_record = await _register_single_file(pptx_file_path, "ppt", metadata_map.get("ppt"))
    js_record = await _register_single_file(js_file_path, "script")
    word_record_new = await _register_single_file(word_file_path, "word", metadata_map.get("word"))

    # 4. 创建版本记录（带 file_id）
    new_version = DBCoursewareVersion(
        session_id=session.id,
        courseware_id=effective_courseware_id,
        parent_version_id=parent_version_id,
        version_num=next_version_num,
        js_file_path=js_file_path,
        pptx_file_path=pptx_file_path,
        word_file_path=word_file_path,
        ppt_file_id=ppt_record.id if ppt_record else (parent_version.ppt_file_id if parent_version else None),
        word_file_id=word_record_new.id if word_record_new else (parent_version.word_file_id if parent_version else None),
        js_file_id=js_record.id if js_record else (parent_version.js_file_id if parent_version else None),
        user_prompt=request.modification
    )
    db.add(new_version)
    await db.flush()

    await db.commit()

    return {
        "id": str(new_version.id),
        "version_num": new_version.version_num,
        "pptx_file_path": new_version.pptx_file_path,
        "js_file_path": new_version.js_file_path,
        "word_file_path": new_version.word_file_path,
        "ppt_file_id": str(new_version.ppt_file_id) if new_version.ppt_file_id else None,
        "word_file_id": str(new_version.word_file_id) if new_version.word_file_id else None,
        "js_file_id": str(new_version.js_file_id) if new_version.js_file_id else None,
        "message": "已根据指示生成新版本"
    }

