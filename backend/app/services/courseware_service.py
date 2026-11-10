"""课件上下文收集与产物登记，供 API 和独立生成 Worker 共用。"""
import logging
import os
import uuid as _uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.entity import GenerationManifest, TeachingIntent
from app.entity.db import DBChatSession, DBChatMessage, DBUploadedFile, DBOutputedFile
from app.agents.services.rag_service import rag_service
from app.agents.services.memory_service import get_memory_context
from app.agents.memory.memory_formatter import format_memory_context
from app.services.knowledge_selection import selection_snapshot

logger = logging.getLogger(__name__)


def _safe_getsize(path: str | None) -> int:
    if not path:
        return 0
    try:
        return os.path.getsize(path)
    except Exception:
        return 0


async def _collect_context(
    db: AsyncSession,
    session: DBChatSession,
    intent: TeachingIntent,
    knowledge_selection: dict | None = None,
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
    selection = knowledge_selection if knowledge_selection is not None else selection_snapshot(session)
    rag_context = ""
    if selection['knowledge_source'] != 'none':
        rag_context = await rag_service.get_augmented_context(
            db, query, user_id=str(session.user_id), **selection,
        )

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
