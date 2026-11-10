"""RAG 检索增强服务 - 基于 pgvector 的知识库管理与检索"""
import logging
import math
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete, or_

from app.config import settings
from app.services.knowledge_index import embedding_signature
from app.agents.services.llm_service import llm_service
from app.entity.db import (
    DBKnowledgeChunk,
    DBKnowledgeDocument,
    DBSessionRAGChunk,
    DBLongTermRAGChunk,
    DBPersonalLibrary,
    DBPersonalLibraryDocument,
    DBPersonalLibraryChunk,
)

logger = logging.getLogger(__name__)


class RAGService:
    """RAG 检索增强服务（pgvector 版）"""

    def __init__(self):
        self.chunk_size = settings.CHUNK_SIZE
        self.chunk_overlap = settings.CHUNK_OVERLAP

    def split_text(self, text_content: str) -> List[str]:
        """将文本分割为固定大小的块"""
        if not text_content.strip():
            return []
        chunks = []
        paragraphs = text_content.split("\n\n")
        current_chunk = ""

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            if len(current_chunk) + len(para) <= self.chunk_size:
                current_chunk += "\n\n" + para if current_chunk else para
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                if len(para) > self.chunk_size:
                    sentences = para.replace("。", "。\n").replace("！", "！\n").replace("？", "？\n").split("\n")
                    current_chunk = ""
                    for sent in sentences:
                        sent = sent.strip()
                        if not sent:
                            continue
                        if len(current_chunk) + len(sent) <= self.chunk_size:
                            current_chunk += sent
                        else:
                            if current_chunk:
                                chunks.append(current_chunk)
                            current_chunk = sent
                else:
                    current_chunk = para

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    async def _get_embedding(self, text_content: str) -> List[float]:
        vector = await llm_service.get_embedding(text_content)
        if len(vector) != settings.EMBEDDING_DIMENSIONS or not all(math.isfinite(value) for value in vector) or not any(vector):
            raise ValueError("向量维度或数值无效")
        return vector

    async def _add_document(self, db, doc_id, text_content, metadata, document_model, chunk_model):
        document = await db.get(document_model, uuid.UUID(str(doc_id)))
        if document is None:
            raise ValueError("文档不存在")
        chunks = self.split_text(text_content)
        db.add_all([chunk_model(doc_id=document.id, chunk_index=index, content=content, metadata_=metadata)
                    for index, content in enumerate(chunks)])
        await db.flush()
        await self.reindex_document(db, document, chunk_model)
        return len(chunks)

    async def add_system_document(self, db: AsyncSession, doc_id: str, text_content: str, metadata: dict = None) -> int:
        return await self._add_document(db, doc_id, text_content, metadata, DBKnowledgeDocument, DBKnowledgeChunk)

    async def add_personal_document(self, db: AsyncSession, doc_id: str, text_content: str, metadata: dict = None) -> int:
        return await self._add_document(db, doc_id, text_content, metadata, DBPersonalLibraryDocument, DBPersonalLibraryChunk)

    async def reindex_document(self, db, document, chunk_model):
        """调用方锁定文档。复用同模型有效向量，失败块保留原文供下次恢复。"""
        chunks = list((await db.scalars(select(chunk_model).where(
            chunk_model.doc_id == document.id,
        ).order_by(chunk_model.chunk_index))).all())
        signature = embedding_signature()
        compatible = document.embedding_model == signature
        llm_service.reset_embedding_availability()
        indexed = 0
        for chunk in chunks:
            if compatible and chunk.embedding is not None:
                indexed += 1
                continue
            try:
                chunk.embedding = await self._get_embedding(chunk.content)
                indexed += 1
            except Exception:
                chunk.embedding = None
                logger.warning("文档向量生成失败 | doc=%s | chunk=%s", document.id, chunk.chunk_index, exc_info=True)
        document.chunk_count = len(chunks)
        document.indexed_chunk_count = indexed
        document.embedding_model = signature
        document.index_status = 'ready' if chunks and indexed == len(chunks) else 'failed'
        document.index_error = None
        if not chunks:
            document.index_error = '未提取到可索引文本，请重新上传可读取的文档'
        elif indexed != len(chunks):
            document.index_error = f'已建立 {indexed}/{len(chunks)} 个向量块，请检查向量服务配置后重建索引'
        await db.flush()

    async def search_system(
        self, db: AsyncSession, query: str, top_k: int = None
    ) -> List[dict]:
        """搜索系统知识库"""
        k = top_k or settings.RAG_TOP_K
        try:
            query_embedding = await self._get_embedding(query)

            results = await db.execute(
                select(
                    DBKnowledgeChunk.content,
                    DBKnowledgeChunk.metadata_,
                    DBKnowledgeChunk.embedding.cosine_distance(query_embedding).label("distance"),
                    DBKnowledgeDocument.filename,
                )
                .select_from(DBKnowledgeChunk)
                .join(DBKnowledgeDocument, DBKnowledgeChunk.doc_id == DBKnowledgeDocument.id)
                .where(
                    DBKnowledgeChunk.embedding.isnot(None),
                    DBKnowledgeDocument.index_status == 'ready',
                    or_(DBKnowledgeDocument.embedding_model.is_(None), DBKnowledgeDocument.embedding_model == embedding_signature()),
                )
                .order_by("distance")
                .limit(k)
            )

            return [
                {
                    "content": row.content,
                    "metadata": row.metadata_,
                    "distance": float(row.distance),
                    "filename": row.filename,
                    "source": "system",
                }
                for row in results
            ]
        except Exception as e:
            logger.warning(f"系统知识库检索失败: {e}")
            return []

    async def search_personal(
        self,
        db: AsyncSession,
        query: str,
        user_id: str,
        library_id: str = None,
        top_k: int = None,
    ) -> List[dict]:
        """搜索个人知识库"""
        k = top_k or settings.RAG_TOP_K
        try:
            query_embedding = await self._get_embedding(query)
            parsed_user_id = uuid.UUID(str(user_id))

            stmt = (
                select(
                    DBPersonalLibraryChunk.content,
                    DBPersonalLibraryChunk.metadata_,
                    DBPersonalLibraryChunk.embedding.cosine_distance(query_embedding).label("distance"),
                    DBPersonalLibraryDocument.filename,
                    DBPersonalLibraryDocument.library_id,
                    DBPersonalLibrary.name.label("library_name"),
                )
                .select_from(DBPersonalLibraryChunk)
                .join(DBPersonalLibraryDocument, DBPersonalLibraryChunk.doc_id == DBPersonalLibraryDocument.id)
                .join(DBPersonalLibrary, DBPersonalLibraryDocument.library_id == DBPersonalLibrary.id)
                .where(
                    DBPersonalLibraryChunk.embedding.isnot(None),
                    DBPersonalLibraryDocument.user_id == parsed_user_id,
                    DBPersonalLibraryDocument.index_status == 'ready',
                    or_(DBPersonalLibraryDocument.embedding_model.is_(None), DBPersonalLibraryDocument.embedding_model == embedding_signature()),
                )
            )

            if library_id:
                stmt = stmt.where(DBPersonalLibraryDocument.library_id == uuid.UUID(str(library_id)))

            stmt = stmt.order_by("distance").limit(k)
            results = await db.execute(stmt)

            return [
                {
                    "content": row.content,
                    "metadata": row.metadata_,
                    "distance": float(row.distance),
                    "filename": row.filename,
                    "library_id": str(row.library_id),
                    "library_name": row.library_name,
                    "source": "personal",
                }
                for row in results
            ]
        except Exception as e:
            logger.warning(f"个人知识库检索失败: {e}")
            return []

    async def search(
        self,
        db: AsyncSession,
        query: str,
        top_k: int = None,
        user_id: str = None,
        library_id: str = None,
        include_system: bool = True,
        include_personal: bool = True,
    ) -> List[dict]:
        """综合搜索知识库（系统 + 个人）"""
        results = []
        k = top_k or settings.RAG_TOP_K

        if include_system:
            system_results = await self.search_system(db, query, k)
            results.extend(system_results)

        if include_personal and user_id:
            personal_results = await self.search_personal(db, query, user_id, library_id, k)
            results.extend(personal_results)

        results.sort(key=lambda x: x.get("distance", 1))
        return results[:k]

    async def get_augmented_context(
        self,
        db: AsyncSession,
        query: str,
        user_id: str = None,
        library_id: str = None,
        knowledge_source: str = "system",
    ) -> str:
        """获取 RAG 增强的上下文"""
        include_system = knowledge_source in ("system", "all")
        include_personal = knowledge_source in ("personal", "all")
        
        results = await self.search(
            db, query, user_id=user_id, library_id=library_id,
            include_system=include_system, include_personal=include_personal
        )
        if not results:
            return ""

        context_parts = []
        for i, r in enumerate(results, 1):
            source_label = "[系统知识库]" if r.get("source") == "system" else f"[个人知识库: {r.get('library_name', '未知')}]"
            context_parts.append(f"{source_label} [参考资料{i}] {r['content']}")

        return "\n\n".join(context_parts)

    async def add_session_turn(
        self,
        db: AsyncSession,
        session_id: str,
        turn_index: int,
        user_message: str,
        assistant_message: str,
        metadata: dict = None,
    ) -> int:
        """将单轮对话增量切片并写入会话级 RAG 库。"""
        turn_text = f"用户: {user_message.strip()}\n助手: {assistant_message.strip()}"
        chunks = self.split_text(turn_text)
        if not chunks:
            return 0

        try:
            parsed_session_id = uuid.UUID(str(session_id))
        except Exception:
            logger.warning("Session RAG add aborted: invalid session_id=%s", session_id)
            return 0

        for idx, chunk_text in enumerate(chunks):
            try:
                embedding = await self._get_embedding(chunk_text)
            except Exception as e:
                logger.warning("Session RAG embedding failed (turn %s chunk %s): %s", turn_index, idx, e)
                embedding = None

            db.add(
                DBSessionRAGChunk(
                    session_id=parsed_session_id,
                    turn_index=turn_index,
                    chunk_index=idx,
                    content=chunk_text,
                    embedding=embedding,
                    metadata_={
                        "turn_index": turn_index,
                        "user_message": user_message[:500],
                        "assistant_message": assistant_message[:500],
                        **(metadata or {}),
                    },
                )
            )

        await db.flush()
        logger.info("Session RAG turn indexed | session_id=%s | turn_index=%s | chunks=%s", session_id, turn_index, len(chunks))
        return len(chunks)

    async def add_long_term_memory(
        self,
        db: AsyncSession,
        user_id: str,
        source_session_id: str,
        turn_index: int,
        content: str,
        metadata: dict = None,
    ) -> bool:
        """写入跨会话长期 RAG，仅保存提炼后的高价值记忆。"""
        normalized_content = (content or "").strip()
        if not normalized_content:
            return False

        try:
            parsed_user_id = uuid.UUID(str(user_id))
            parsed_session_id = uuid.UUID(str(source_session_id))
        except Exception:
            logger.warning(
                "Long-term RAG add aborted: invalid user_id=%s or session_id=%s",
                user_id,
                source_session_id,
            )
            return False

        try:
            embedding = await self._get_embedding(normalized_content)
        except Exception as e:
            logger.warning("Long-term RAG embedding failed | error=%s", e)
            embedding = None

        db.add(
            DBLongTermRAGChunk(
                user_id=parsed_user_id,
                source_session_id=parsed_session_id,
                turn_index=turn_index,
                content=normalized_content,
                embedding=embedding,
                metadata_=metadata or {},
            )
        )
        await db.flush()
        logger.info(
            "Long-term RAG memory indexed | user_id=%s | session_id=%s | turn_index=%s",
            user_id,
            source_session_id,
            turn_index,
        )
        return True

    @staticmethod
    def _compute_time_weighted_score(distance: float, created_at: datetime) -> float:
        distance = max(float(distance), 0.0)
        similarity = 1.0 / (1.0 + distance)
        created_at_utc = created_at.astimezone(timezone.utc) if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
        age_days = max((datetime.now(timezone.utc) - created_at_utc).total_seconds() / 86400.0, 0.0)
        decay_days = max(float(settings.SESSION_RAG_TIME_DECAY_DAYS), 1.0)
        time_weight = math.exp(-age_days / decay_days)
        return similarity * time_weight

    async def search_session_memory(
        self,
        db: AsyncSession,
        session_id: str,
        query: str,
        top_k: int = None,
    ) -> List[dict]:
        """检索当前会话历史轮次的向量块。"""
        try:
            parsed_session_id = uuid.UUID(str(session_id))
        except Exception:
            logger.warning("Session RAG search aborted: invalid session_id=%s", session_id)
            return []

        k = top_k or settings.SESSION_RAG_TOP_K
        try:
            query_embedding = await self._get_embedding(query)
            candidate_limit = max(k * max(settings.SESSION_RAG_CANDIDATE_MULTIPLIER, 1), k)
            results = await db.execute(
                select(
                    DBSessionRAGChunk.content,
                    DBSessionRAGChunk.metadata_,
                    DBSessionRAGChunk.created_at,
                    DBSessionRAGChunk.embedding.cosine_distance(query_embedding).label("distance"),
                )
                .where(
                    DBSessionRAGChunk.session_id == parsed_session_id,
                    DBSessionRAGChunk.embedding.isnot(None),
                )
                .order_by("distance")
                .limit(candidate_limit)
            )
            ranked_results = [
                {
                    "content": row.content,
                    "metadata": row.metadata_,
                    "distance": float(row.distance),
                    "created_at": row.created_at,
                    "weighted_score": self._compute_time_weighted_score(row.distance, row.created_at),
                }
                for row in results
            ]
            ranked_results.sort(key=lambda item: item["weighted_score"], reverse=True)
            return ranked_results[:k]
        except Exception as e:
            logger.warning("Session RAG search failed | session_id=%s | error=%s", session_id, e)
            return []

    async def get_session_augmented_context(
        self,
        db: AsyncSession,
        session_id: str,
        query: str,
        top_k: int = None,
    ) -> str:
        """将会话级 RAG 检索结果整理成可注入 prompt 的上下文。"""
        results = await self.search_session_memory(
            db=db,
            session_id=session_id,
            query=query,
            top_k=top_k,
        )
        if not results:
            return ""

        parts = []
        for i, item in enumerate(results, 1):
            turn_index = (item.get("metadata") or {}).get("turn_index")
            turn_label = f"第{turn_index}轮" if turn_index else "历史轮次"
            parts.append(f"[会话历史参考{i} | {turn_label}] {item['content']}")
        return "\n\n".join(parts)

    async def search_cross_session_memory(
        self,
        db: AsyncSession,
        user_id: str,
        query: str,
        current_session_id: str | None = None,
        top_k: int = None,
    ) -> List[dict]:
        """检索用户跨会话高价值历史记忆。"""
        try:
            parsed_user_id = uuid.UUID(str(user_id))
        except Exception:
            logger.warning("Cross-session RAG search aborted: invalid user_id=%s", user_id)
            return []

        parsed_current_session_id = None
        if current_session_id:
            try:
                parsed_current_session_id = uuid.UUID(str(current_session_id))
            except Exception:
                logger.warning("Cross-session RAG search ignored invalid current_session_id=%s", current_session_id)

        k = top_k or settings.CROSS_SESSION_RAG_TOP_K
        try:
            query_embedding = await self._get_embedding(query)
            candidate_limit = max(k * max(settings.SESSION_RAG_CANDIDATE_MULTIPLIER, 1), k)
            stmt = (
                select(
                    DBLongTermRAGChunk.content,
                    DBLongTermRAGChunk.metadata_,
                    DBLongTermRAGChunk.created_at,
                    DBLongTermRAGChunk.turn_index,
                    DBLongTermRAGChunk.source_session_id,
                    DBLongTermRAGChunk.embedding.cosine_distance(query_embedding).label("distance"),
                )
                .where(
                    DBLongTermRAGChunk.user_id == parsed_user_id,
                    DBLongTermRAGChunk.embedding.isnot(None),
                )
                .order_by("distance")
                .limit(candidate_limit)
            )
            if parsed_current_session_id:
                stmt = stmt.where(DBLongTermRAGChunk.source_session_id != parsed_current_session_id)

            results = await db.execute(stmt)
            ranked_results = [
                {
                    "content": row.content,
                    "metadata": row.metadata_,
                    "distance": float(row.distance),
                    "created_at": row.created_at,
                    "turn_index": row.turn_index,
                    "source_session_id": str(row.source_session_id),
                    "weighted_score": self._compute_time_weighted_score(row.distance, row.created_at),
                }
                for row in results
            ]
            ranked_results.sort(key=lambda item: item["weighted_score"], reverse=True)
            return ranked_results[:k]
        except Exception as e:
            logger.warning("Cross-session RAG search failed | user_id=%s | error=%s", user_id, e)
            return []

    async def get_cross_session_augmented_context(
        self,
        db: AsyncSession,
        user_id: str,
        query: str,
        current_session_id: str | None = None,
        top_k: int = None,
    ) -> str:
        """将跨会话高价值检索结果整理成 prompt 上下文。"""
        results = await self.search_cross_session_memory(
            db=db,
            user_id=user_id,
            query=query,
            current_session_id=current_session_id,
            top_k=top_k,
        )
        if not results:
            return ""

        parts = []
        for i, item in enumerate(results, 1):
            turn_index = item.get("turn_index")
            turn_label = f"源会话第{turn_index}轮" if turn_index else "源会话记忆"
            parts.append(f"[跨会话记忆{i} | {turn_label}] {item['content']}")
        return "\n\n".join(parts)

    async def get_system_stats(self, db: AsyncSession) -> dict:
        """获取系统知识库统计信息"""
        doc_result = await db.execute(select(func.count(DBKnowledgeDocument.id)))
        doc_count = doc_result.scalar() or 0

        chunk_result = await db.execute(select(func.count(DBKnowledgeChunk.id)))
        chunk_count = chunk_result.scalar() or 0

        return {"total_documents": doc_count, "total_chunks": chunk_count}

    async def get_personal_stats(
        self, db: AsyncSession, user_id: str
    ) -> dict:
        """获取个人知识库统计信息"""
        parsed_user_id = uuid.UUID(str(user_id))

        library_result = await db.execute(
            select(func.count(DBPersonalLibrary.id)).where(
                DBPersonalLibrary.user_id == parsed_user_id
            )
        )
        library_count = library_result.scalar() or 0

        doc_result = await db.execute(
            select(func.count(DBPersonalLibraryDocument.id)).where(
                DBPersonalLibraryDocument.user_id == parsed_user_id
            )
        )
        doc_count = doc_result.scalar() or 0

        chunk_result = await db.execute(
            select(func.count(DBPersonalLibraryChunk.id))
            .select_from(DBPersonalLibraryChunk)
            .join(DBPersonalLibraryDocument, DBPersonalLibraryChunk.doc_id == DBPersonalLibraryDocument.id)
            .where(DBPersonalLibraryDocument.user_id == parsed_user_id)
        )
        chunk_count = chunk_result.scalar() or 0

        return {
            "total_libraries": library_count,
            "total_documents": doc_count,
            "total_chunks": chunk_count,
        }

    async def delete_system_document(self, db: AsyncSession, doc_id: str):
        """删除系统知识库中的文档所有块"""
        result = await db.execute(
            delete(DBKnowledgeChunk).where(DBKnowledgeChunk.doc_id == doc_id)
        )
        await db.flush()
        logger.info(f"已删除系统知识库文档 {doc_id} 的向量块")

    async def delete_personal_document(self, db: AsyncSession, doc_id: str):
        """删除个人知识库中的文档所有块"""
        result = await db.execute(
            delete(DBPersonalLibraryChunk).where(DBPersonalLibraryChunk.doc_id == doc_id)
        )
        await db.flush()
        logger.info(f"已删除个人知识库文档 {doc_id} 的向量块")


rag_service = RAGService()
