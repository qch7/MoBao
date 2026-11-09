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

from app.entity import GenerateRequest, ModifyRequest, CoursewareStatus, TeachingIntent, GenerationManifest
from app.entity.db import DBChatSession, DBCoursewareResult, DBUploadedFile, DBChatMessage, DBUser, DBOutputedFile, DBFileSeqCounter
from sqlalchemy import text
from app.agents.services.agent_ppt_generator import agent_ppt_generator_service
from app.agents.services.llm_service import get_active_llm_configs_for_user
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
                try:
                    parsed_file_id = _uuid.UUID(str(file_id))
                except (ValueError, TypeError):
                    continue
                file_result = await db.execute(
                    select(DBUploadedFile).where(
                        DBUploadedFile.id == parsed_file_id,
                        DBUploadedFile.user_id == session.user_id,
                    )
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


async def _allocate_seq(db: AsyncSession, session_id: _uuid.UUID, kind: str) -> int:
    """通过 file_seq_counters 表的 upsert + 行锁原子分配 seq。"""
    result = await db.execute(
        text(
            "INSERT INTO file_seq_counters (session_id, kind, next_seq) "
            "VALUES (:sid, :kind, 2) "
            "ON CONFLICT (session_id, kind) "
            "DO UPDATE SET next_seq = file_seq_counters.next_seq + 1 "
            "RETURNING next_seq - 1 AS seq"
        ),
        {"sid": session_id, "kind": kind},
    )
    row = result.fetchone()
    return row[0]


async def _register_file(
    db: AsyncSession,
    file_path: str,
    kind: str,
    *,
    user_id: _uuid.UUID,
    session_id: _uuid.UUID,
    courseware_id: _uuid.UUID,
    parent_file_id: _uuid.UUID | None = None,
    primary_file_id: _uuid.UUID | None = None,
    user_prompt: str | None = None,
    metadata_json: dict | None = None,
) -> DBOutputedFile:
    """注册单个产出文件。主产物自动分配 seq，副产物 seq=0。"""
    seq = 0
    if primary_file_id is None:
        # 主产物：分配唯一递增 seq
        seq = await _allocate_seq(db, session_id, kind)

    record = DBOutputedFile(
        user_id=user_id,
        session_id=session_id,
        courseware_id=courseware_id,
        kind=kind,
        filename=os.path.basename(file_path),
        file_path=file_path,
        file_size=_safe_getsize(file_path),
        parent_file_id=parent_file_id,
        primary_file_id=primary_file_id,
        user_prompt=user_prompt,
        seq=seq,
        metadata_json=metadata_json,
    )
    db.add(record)
    await db.flush()
    return record


class _RegistrationResult:
    """注册结果，支持 .primary 直接访问主产物，.values() 返回所有记录的扁平列表。"""

    def __init__(self, primary: DBOutputedFile):
        self.primary = primary
        self._all: list[DBOutputedFile] = [primary]

    def add(self, record: DBOutputedFile):
        self._all.append(record)

    def values(self) -> list[DBOutputedFile]:
        return list(self._all)


async def _register_generation_outputs(
    db: AsyncSession,
    manifest: GenerationManifest,
    *,
    user_id: _uuid.UUID,
    session_id: _uuid.UUID,
    courseware_id: _uuid.UUID,
    parent_file_id: _uuid.UUID | None = None,
    user_prompt: str | None = None,
) -> _RegistrationResult:
    """注册 GenerationManifest 中的主产物及其副产物。

    Returns:
        _RegistrationResult — .primary 为主产物，.values() 为所有记录的扁平列表。
    """
    # 1. 注册主产物
    primary_record = await _register_file(
        db, manifest.primary, manifest.kind,
        user_id=user_id,
        session_id=session_id,
        courseware_id=courseware_id,
        parent_file_id=parent_file_id,
        user_prompt=user_prompt,
        metadata_json=manifest.metadata,
    )
    result = _RegistrationResult(primary_record)

    # 2. 注册副产物（script, image, ...）
    for asset_kind, paths in manifest.assets.items():
        for path in paths:
            asset_record = await _register_file(
                db, path, asset_kind,
                user_id=user_id,
                session_id=session_id,
                courseware_id=courseware_id,
                primary_file_id=primary_record.id,
            )
            result.add(asset_record)

    return result


def _serialize_output_file(f: DBOutputedFile) -> dict:
    return {
        "id": str(f.id),
        "kind": f.kind,
        "filename": f.filename,
        "file_size": f.file_size,
        "seq": f.seq,
        "parent_file_id": str(f.parent_file_id) if f.parent_file_id else None,
        "primary_file_id": str(f.primary_file_id) if f.primary_file_id else None,
        "user_prompt": f.user_prompt,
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

    # 复用同一 session 下已有的课件记录，避免多次生成产生多个 courseware 导致文件分散
    existing_cw = await db.execute(
        select(DBCoursewareResult)
        .where(DBCoursewareResult.session_id == session.id)
        .order_by(DBCoursewareResult.created_at.desc())
    )
    db_result = existing_cw.scalars().first()
    if db_result:
        db_result.status = CoursewareStatus.GENERATING.value
    else:
        db_result = DBCoursewareResult(
            session_id=session.id,
            status=CoursewareStatus.GENERATING.value,
        )
        db.add(db_result)
    # 立即提交"生成中"状态并释放该课件行的锁：Agent 生成 PPT 可能持续十几分钟，
    # 不能一直占着事务，否则同一会话的再次生成/重试会被行锁卡住
    await db.commit()

    # 用于收集结构化元数据，后续附加到文件记录中
    metadata_map: dict[str, dict] = {}

    try:
        # 收集上下文（附件摘要 + RAG）
        reference_summary, rag_context = await _collect_context(db, session, intent)
        llm_configs = await get_active_llm_configs_for_user(user.id, db)
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error(f"课件生成失败（收集上下文）: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"课件生成失败: {str(e)}")

    async def _generate_ppt():
        # 优先自研 Agent 引擎，失败回退 python-pptx
        try:
            return await agent_ppt_generator_service.generate(
                intent=intent,
                session_id=str(session.id),
                reference_summary=reference_summary,
                rag_context=rag_context,
                blueprint=session.blueprint,
                enable_web_search=request.enable_web_search,
                enable_ai_image=request.enable_ai_image,
                llm_configs=llm_configs,
            )
        except Exception as agent_err:
            logger.warning(f"Agent PPT 生成失败，回退到 python-pptx: {agent_err}")
            return await ppt_generator_service.generate(
                intent, str(session.id), reference_summary, rag_context
            )

    async def _generate_word():
        return await word_generator_service.generate(
            intent=intent,
            session_id=str(session.id),
            reference_summary=reference_summary,
            rag_context=rag_context,
        )

    async def _generate_game():
        return await game_generator_service.generate(intent, str(session.id), request.game_type)

    tasks = [
        ("ppt", "PPT 课件", request.generate_ppt, _generate_ppt),
        ("word", "Word 教案", request.generate_word, _generate_word),
        ("game", "互动游戏", request.generate_game, _generate_game),
    ]

    # 各产物独立生成：某一项失败不影响其他已生成的产物被保存
    all_registered: list[DBOutputedFile] = []
    failed: dict[str, str] = {}
    requested = [t for t in tasks if t[2]]
    for kind, label, _, run in requested:
        try:
            manifest = await run()
            async with db.begin_nested():
                records = await _register_generation_outputs(
                    db, manifest,
                    user_id=user.id,
                    session_id=session.id,
                    courseware_id=db_result.id,
                    user_prompt="原始生成",
                )
            # 每个产物登记后立刻提交，后续步骤失败或请求中断也不会丢掉已完成的产物
            await db.commit()
            all_registered.extend(records.values())
        except Exception as e:
            logger.error(f"{label}生成失败: {e}", exc_info=True)
            failed[kind] = f"{label}生成失败: {str(e)[:300]}"

    if requested and len(failed) == len(requested):
        db_result.status = CoursewareStatus.FAILED.value
        await db.commit()
        raise HTTPException(status_code=500, detail="课件生成失败: " + "；".join(failed.values()))

    db_result.status = CoursewareStatus.COMPLETED.value
    await db.flush()

    message = "课件生成成功！"
    if failed:
        message = "部分产物生成失败：" + "；".join(failed.values())

    return {
        "id": str(db_result.id),
        "status": db_result.status,
        "files": [_serialize_output_file(f) for f in all_registered],
        "failed": failed,
        "message": message,
    }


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

    # 按 session 聚合所有产出文件，避免多次生成时遗漏早期文件
    files_result = await db.execute(
        select(DBOutputedFile)
        .where(DBOutputedFile.session_id == db_result.session_id)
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

        # 智能体可能绕过了 /generate 接口直接写入了文件，懒加载一个空壳 CoursewareResult 防止 404。
        # 注意：不再扫描目录注册文件。多智能体写入的文件需要由智能体自身调用注册链路完成登记。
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
            status=CoursewareStatus.COMPLETED.value,
        )
        db.add(db_result)
        await db.flush()
        await db.commit()
        files = []
    else:
        # 按 session 聚合所有 courseware 的文件，避免遗漏历史生成的文件
        files_result = await db.execute(
            select(DBOutputedFile)
            .where(DBOutputedFile.session_id == _uuid.UUID(session_id))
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


# ─── 版本树 / 副产物 API ──────────────────────────────────

@router.get("/session/{session_id}/files/tree")
async def get_file_version_tree(
    session_id: str,
    kind: str = "ppt",
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回某 session 下指定 kind 的主产物版本树。

    每个节点包含 seq（全局唯一标签）、depth（距根的层级深度）、asset_count（副产物数量）。
    """
    # 鉴权
    session_result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == _uuid.UUID(session_id),
            DBChatSession.user_id == user.id,
        )
    )
    if not session_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="会话不存在")

    sid = _uuid.UUID(session_id)

    # 查出该 kind 的所有主产物（primary_file_id IS NULL）
    files_result = await db.execute(
        select(DBOutputedFile)
        .where(
            DBOutputedFile.session_id == sid,
            DBOutputedFile.kind == kind,
            DBOutputedFile.primary_file_id.is_(None),
        )
        .order_by(DBOutputedFile.seq.asc())
    )
    files = list(files_result.scalars().all())

    if not files:
        return []

    # 构建 id → file 映射和 id → children 映射
    file_map = {f.id: f for f in files}

    # 计算 depth（距根的层级数）
    def _calc_depth(f: DBOutputedFile) -> int:
        depth = 0
        visited = set()
        cur = f
        while cur.parent_file_id and cur.parent_file_id in file_map and cur.id not in visited:
            visited.add(cur.id)
            cur = file_map[cur.parent_file_id]
            depth += 1
        return depth

    # 批量查询副产物数量
    asset_count_result = await db.execute(
        text(
            "SELECT primary_file_id, COUNT(*) "
            "FROM outputed_files "
            "WHERE session_id = :sid AND primary_file_id IS NOT NULL "
            "GROUP BY primary_file_id"
        ),
        {"sid": sid},
    )
    asset_counts = {row[0]: row[1] for row in asset_count_result.fetchall()}

    result = []
    for f in files:
        result.append({
            "id": str(f.id),
            "filename": f.filename,
            "seq": f.seq,
            "user_prompt": f.user_prompt,
            "parent_file_id": str(f.parent_file_id) if f.parent_file_id else None,
            "depth": _calc_depth(f),
            "created_at": f.created_at.isoformat() if f.created_at else None,
            "metadata": f.metadata_json,
            "asset_count": asset_counts.get(f.id, 0),
        })

    return result


@router.get("/files/{file_id}/assets")
async def get_file_assets(
    file_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """返回某个主产物的所有副产物（script, image 等）。"""
    # 校验主产物归属
    primary_result = await db.execute(
        select(DBOutputedFile).where(
            DBOutputedFile.id == _uuid.UUID(file_id),
            DBOutputedFile.user_id == user.id,
        )
    )
    primary = primary_result.scalar_one_or_none()
    if not primary:
        raise HTTPException(status_code=404, detail="文件不存在")

    assets_result = await db.execute(
        select(DBOutputedFile)
        .where(DBOutputedFile.primary_file_id == primary.id)
        .order_by(DBOutputedFile.kind, DBOutputedFile.created_at)
    )
    assets = assets_result.scalars().all()

    return [
        {
            "id": str(a.id),
            "kind": a.kind,
            "filename": a.filename,
            "file_size": a.file_size,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in assets
    ]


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
    """根据教师修改意见重新生成课件（整体重做）"""
    db_result = await _get_courseware(db, request.courseware_id, user.id)
    if not db_result:
        raise HTTPException(status_code=404, detail="课件不存在")

    session_result = await db.execute(
        select(DBChatSession).where(DBChatSession.id == db_result.session_id)
    )
    session = session_result.scalar_one_or_none()
    if not session or not session.teaching_intent:
        raise HTTPException(status_code=400, detail="会话或意图不存在")

    intent_data = dict(session.teaching_intent)
    intent_data["additional_notes"] = intent_data.get("additional_notes", "") + f"\n【修改意见】{request.modification}"
    intent = TeachingIntent(**intent_data)

    reference_summary, rag_context = await _collect_context(db, session, intent)

    # 查询该课件已有的文件类型
    existing_files_result = await db.execute(
        select(DBOutputedFile.kind)
        .where(DBOutputedFile.courseware_id == db_result.id)
    )
    existing_kinds = set(existing_files_result.scalars().all())

    # 解析父节点：优先前端传入，兼容旧调用 fallback 取最新
    parent_inferred = False

    async def _resolve_parent(target_file_id: str | None, kind: str) -> _uuid.UUID | None:
        nonlocal parent_inferred
        if target_file_id:
            return _uuid.UUID(target_file_id)
        # Fallback：取同 session+kind 最新主产物
        r = await db.execute(
            select(DBOutputedFile.id)
            .where(
                DBOutputedFile.session_id == db_result.session_id,
                DBOutputedFile.kind == kind,
                DBOutputedFile.primary_file_id.is_(None),  # 仅主产物
            )
            .order_by(DBOutputedFile.seq.desc())
        )
        fid = r.scalars().first()
        if fid:
            parent_inferred = True
        return fid

    try:
        all_registered: list[DBOutputedFile] = []

        if "ppt" in existing_kinds:
            ppt_parent_id = await _resolve_parent(request.target_ppt_file_id, "ppt")
            try:
                ppt_manifest = await agent_ppt_generator_service.generate(
                    intent=intent,
                    session_id=str(db_result.session_id),
                    reference_summary=reference_summary,
                    rag_context=rag_context,
                    blueprint=session.blueprint,
                    llm_configs=await get_active_llm_configs_for_user(user.id, db),
                )
            except Exception as agent_err:
                logger.warning(f"Agent PPT 修改生成失败，回退: {agent_err}")
                ppt_manifest = await ppt_generator_service.generate(
                    intent, str(db_result.session_id),
                    reference_summary=reference_summary,
                    rag_context=rag_context,
                )
            ppt_records = await _register_generation_outputs(
                db, ppt_manifest,
                user_id=user.id,
                session_id=db_result.session_id,
                courseware_id=db_result.id,
                parent_file_id=ppt_parent_id,
                user_prompt=request.modification,
            )
            all_registered.extend(ppt_records.values())

        if "word" in existing_kinds:
            word_parent_id = await _resolve_parent(request.target_word_file_id, "word")
            word_manifest = await word_generator_service.generate(
                intent=intent,
                session_id=str(db_result.session_id),
                reference_summary=reference_summary,
                rag_context=rag_context,
            )
            word_records = await _register_generation_outputs(
                db, word_manifest,
                user_id=user.id,
                session_id=db_result.session_id,
                courseware_id=db_result.id,
                parent_file_id=word_parent_id,
                user_prompt=request.modification,
            )
            all_registered.extend(word_records.values())

        await db.flush()

        return {
            "id": str(db_result.id),
            "status": "completed",
            "files": [_serialize_output_file(f) for f in all_registered],
            "parent_inferred": parent_inferred,
            "message": "课件已根据修改意见重新生成",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"修改失败: {str(e)}")


@router.post("/edit")
async def edit_courseware_via_patch(request: ModifyRequest, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """基于补丁机制对已有课件进行对话式修改"""
    # 1. 查找会话
    session_result = await db.execute(
        select(DBChatSession).where(
            DBChatSession.id == request.session_id,
            DBChatSession.user_id == user.id,
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")

    # 2. 解析目标文件（前端传 target_file_id，否则 fallback 取最新主产物）
    parent_file: DBOutputedFile | None = None
    if request.target_file_id:
        pf_result = await db.execute(
            select(DBOutputedFile).where(
                DBOutputedFile.id == _uuid.UUID(request.target_file_id),
                DBOutputedFile.session_id == session.id,
                DBOutputedFile.user_id == user.id,
            )
        )
        parent_file = pf_result.scalar_one_or_none()
        if not parent_file:
            raise HTTPException(status_code=403, detail="目标文件不存在或不属于当前会话")
    else:
        # Fallback: 取 target_kind 的最新主产物
        fallback_kind = request.target_kind
        pf_result = await db.execute(
            select(DBOutputedFile)
            .where(
                DBOutputedFile.session_id == session.id,
                DBOutputedFile.kind == fallback_kind,
                DBOutputedFile.primary_file_id.is_(None),
            )
            .order_by(DBOutputedFile.seq.desc())
        )
        parent_file = pf_result.scalars().first()

    edit_manifest: GenerationManifest | None = None

    if request.target_kind == "ppt":
        # 查找该 PPT 对应的 JS 脚本（通过 primary_file_id 反查，kind='script'）
        js_file_path: str | None = None
        if parent_file:
            script_result = await db.execute(
                select(DBOutputedFile).where(
                    DBOutputedFile.primary_file_id == parent_file.id,
                    DBOutputedFile.kind == "script",
                )
            )
            script_file = script_result.scalar_one_or_none()
            if script_file:
                js_file_path = script_file.file_path

        if not js_file_path:
            # Fallback: 取最新 script
            script_file_result = await db.execute(
                select(DBOutputedFile).where(
                    DBOutputedFile.session_id == session.id,
                    DBOutputedFile.kind == "script",
                ).order_by(DBOutputedFile.created_at.desc())
            )
            script_file = script_file_result.scalars().first()
            if not script_file:
                raise HTTPException(status_code=404, detail="找不到原生成PPT脚本，无法进行基于对话的修改，请先重新生成。")
            js_file_path = script_file.file_path

        if not os.path.exists(js_file_path):
            raise HTTPException(status_code=404, detail="PPT脚本文件在系统中已丢失")

        try:
            edit_manifest = await editor_ppt_generator_service.generate_edit(
                session_id=str(session.id),
                original_js_path=js_file_path,
                user_prompt=request.modification,
            )
        except Exception as e:
            logger.error(f"PPT修补编辑生成失败: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"PPT修补编辑生成失败: {str(e)}")

    elif request.target_kind == "word":
        if not parent_file:
            raise HTTPException(status_code=404, detail="找不到原Word教案，无法进行基于对话的修改，请先重新生成。")
        if not parent_file.metadata_json:
            raise HTTPException(status_code=404, detail="未找到原始Word教案的大纲数据，无法修改。")

        try:
            edit_manifest = await word_generator_service.generate_edit(
                session_id=str(session.id),
                original_metadata_json=parent_file.metadata_json,
                user_prompt=request.modification,
            )
        except Exception as e:
            logger.error(f"Word重写编辑生成失败: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Word重写编辑生成失败: {str(e)}")
    else:
        raise HTTPException(status_code=400, detail="不支持的修改目标类型。")

    # 3. courseware_id 校验与兜底
    effective_courseware_id: _uuid.UUID
    if request.courseware_id:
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

    # 4. 注册新文件（parent_file_id 指向被编辑的文件）
    records = await _register_generation_outputs(
        db, edit_manifest,
        user_id=user.id,
        session_id=session.id,
        courseware_id=effective_courseware_id,
        parent_file_id=parent_file.id if parent_file else None,
        user_prompt=request.modification,
    )

    await db.flush()
    await db.commit()

    primary = records.primary
    return {
        "id": str(primary.id),
        "seq": primary.seq,
        "file_id": str(primary.id),
        "parent_file_id": str(primary.parent_file_id) if primary.parent_file_id else None,
        "message": "已根据指示生成新版本",
    }

