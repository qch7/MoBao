"""RAG 检索增强服务 - 基于 pgvector 的知识库管理与检索"""
import logging
import math
import uuid
from datetime import datetime, timezone
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete

from app.config import settings
from app.agents.services.llm_service import llm_service
from app.entity.db import DBKnowledgeChunk, DBSessionRAGChunk, DBLongTermRAGChunk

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
        # 先按段落分割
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
                # 如果单个段落超过chunk_size，按句子再分割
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
        """通过 LLM 服务获取文本向量"""
        return await llm_service.get_embedding(text_content)

    async def add_document(
        self, db: AsyncSession, doc_id: str, text_content: str, metadata: dict = None
    ) -> int:
        """将文档分块并存入 pgvector"""
        chunks = self.split_text(text_content)
        if not chunks:
            return 0

        for i, chunk_text in enumerate(chunks):
            try:
                embedding = await self._get_embedding(chunk_text)
            except Exception as e:
                logger.warning(f"Embedding 生成失败 (chunk {i}): {e}")
                embedding = None

            chunk = DBKnowledgeChunk(
                doc_id=doc_id,
                chunk_index=i,
                content=chunk_text,
                embedding=embedding,
                metadata_=metadata,
            )
            db.add(chunk)

        await db.flush()
        logger.info(f"文档 {doc_id} 已添加到知识库，共 {len(chunks)} 个文本块")
        return len(chunks)

    async def search(
        self, db: AsyncSession, query: str, top_k: int = None
    ) -> List[dict]:
        """基于向量相似度检索相关文本块"""
        k = top_k or settings.RAG_TOP_K
        try:
            query_embedding = await self._get_embedding(query)

            # 使用 pgvector 的余弦距离排序
            results = await db.execute(
                select(
                    DBKnowledgeChunk.content,
                    DBKnowledgeChunk.metadata_,
                    DBKnowledgeChunk.embedding.cosine_distance(query_embedding).label("distance"),
                )
                .where(DBKnowledgeChunk.embedding.isnot(None))
                .order_by("distance")
                .limit(k)
            )

            return [
                {
                    "content": row.content,
                    "metadata": row.metadata_,
                    "distance": float(row.distance),
                }
                for row in results
            ]
        except Exception as e:
            logger.warning(f"知识库检索失败: {e}")
            return []

    async def get_augmented_context(self, db: AsyncSession, query: str) -> str:
        """获取 RAG 增强的上下文"""
        results = await self.search(db, query)
        if not results:
            return ""

        context_parts = []
        for i, r in enumerate(results, 1):
            context_parts.append(f"[参考资料{i}] {r['content']}")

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

    async def get_stats(self, db: AsyncSession) -> dict:
        """获取知识库统计信息"""
        result = await db.execute(select(func.count(DBKnowledgeChunk.id)))
        total_chunks = result.scalar() or 0
        return {"total_chunks": total_chunks}

    async def delete_document(self, db: AsyncSession, doc_id: str):
        """删除知识库中的文档所有块"""
        result = await db.execute(
            delete(DBKnowledgeChunk).where(DBKnowledgeChunk.doc_id == doc_id)
        )
        await db.flush()
        logger.info(f"已删除文档 {doc_id} 的向量块")


# 全局实例
rag_service = RAGService()
