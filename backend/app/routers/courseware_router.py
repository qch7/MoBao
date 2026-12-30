"""课件生成 API（PostgreSQL 持久化版）"""
import asyncio
import logging
import os
from pathlib import Path
from typing import Optional
import uuid as _uuid
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.routers.path_ids import reject_malformed_ids
from app.entity import GenerateRequest, CoursewareStatus
from app.entity.db import DBChatSession, DBCoursewareResult, DBUser, DBOutputedFile
from sqlalchemy import text
from app.services.courseware_service import _serialize_output_file
from app.services.office_converter import convert_office_file
from app.services.auth_service import get_current_user
from app.database import get_db
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/courseware", tags=["课件生成"], dependencies=[Depends(reject_malformed_ids)])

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


def _build_preview_pdf_path(source_path: str) -> Path:
    source = Path(source_path)
    return source.with_name(f"{source.stem}.preview.pdf")


def _convert_office_to_pdf(source_path: str) -> str:
    source = Path(source_path)
    if not source.exists():
        raise FileNotFoundError(f"源文件不存在: {source}")
    preview_pdf = _build_preview_pdf_path(source_path)
    if preview_pdf.exists() and preview_pdf.stat().st_mtime >= source.stat().st_mtime:
        return str(preview_pdf)
    return convert_office_file(source, preview_pdf)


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


# ─── API 路由 ──────────────────────────────────────────────

@router.post("/generate")
async def generate_courseware(request: GenerateRequest, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """兼容同步调用，实际执行由持久化队列中的独立 Worker 完成。"""
    from app.services.generation_tasks import submit_task, wait_for_result

    task = await submit_task(db, request, user.id)
    return await wait_for_result(task.id, user.id)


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
