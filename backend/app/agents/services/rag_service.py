"""RAG 检索增强服务 - 基于 pgvector 的知识库管理与检索"""
import logging
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete, text

from app.config import settings
from app.agents.services.llm_service import llm_service
from app.entity.db import DBKnowledgeChunk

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
