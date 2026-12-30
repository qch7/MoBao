"""知识库文档的向量索引：入库时只保存文本块并标记 pending，由 Worker 分批生成向量。"""
import logging

from sqlalchemy import func, select, update

from app.agents.services.llm_service import llm_service
from app.agents.services.rag_service import EMBEDDING_BATCH_SIZE, rag_service
from app.config import settings
from app.database import AsyncSessionLocal
from app.entity.db import (
    DBKnowledgeChunk, DBKnowledgeDocument, DBPersonalLibraryChunk, DBPersonalLibraryDocument,
)
from app.services.embedding_model import embedding_signature

logger = logging.getLogger(__name__)
CHUNK_MODELS = {
    DBKnowledgeDocument: DBKnowledgeChunk,
    DBPersonalLibraryDocument: DBPersonalLibraryChunk,
}


def index_state(document):
    status = document.index_status
    error = document.index_error
    if document.embedding_model and document.embedding_model != embedding_signature():
        status = 'needs_rebuild'
        error = '向量模型配置已变更，请重建索引'
    return {
        'index_status': status,
        'indexed_chunk_count': document.indexed_chunk_count,
        'index_error': error,
        'embedding_model': document.embedding_model,
    }


async def add_document_text(db, document, text_content, metadata):
    """保存文档的文本块并排队建立索引，向量由 Worker 生成。"""
    chunk_model = CHUNK_MODELS[type(document)]
    db.add_all([
        chunk_model(doc_id=document.id, chunk_index=index, content=content, metadata_=metadata)
        for index, content in enumerate(rag_service.split_text(text_content))
    ])
    await db.flush()
    await queue_index(db, document)


async def queue_index(db, document):
    """标记文档等待索引。同一向量模型下已有的向量保留，只补缺失的块。"""
    chunk_model = CHUNK_MODELS[type(document)]
    signature = embedding_signature()
    if document.embedding_model != signature:
        await db.execute(update(chunk_model).where(chunk_model.doc_id == document.id).values(embedding=None))
        document.embedding_model = signature
    await _refresh_counts(db, document)
    document.index_error = None
    if not document.chunk_count:
        document.index_status = 'failed'
        document.index_error = '未提取到可索引文本，请重新上传可读取的文档'
    else:
        document.index_status = 'ready' if document.indexed_chunk_count == document.chunk_count else 'pending'
    await db.flush()


async def _refresh_counts(db, document):
    chunk_model = CHUNK_MODELS[type(document)]
    document.chunk_count, document.indexed_chunk_count = (await db.execute(
        select(func.count(), func.count(chunk_model.embedding)).where(chunk_model.doc_id == document.id)
    )).one()


async def index_next_document() -> bool:
    """为一个等待中的文档建立索引，没有等待的文档时返回 False。

    每批单独提交：进度随时可见，进程中断后从未完成的块继续；行锁保证多个 Worker 不会同时处理同一批。
    """
    for document_model in CHUNK_MODELS:
        async with AsyncSessionLocal() as db:
            document_id = await db.scalar(
                select(document_model.id).where(document_model.index_status == 'pending')
                .order_by(document_model.created_at).limit(1)
            )
        if document_id is not None:
            llm_service.reset_embedding_availability()
            position = -1
            while position is not None:
                position = await _index_batch(document_model, document_id, position)
            return True
    return False


async def _index_batch(document_model, document_id, position) -> int | None:
    """处理 position 之后的一批缺失向量的块，返回新的位置；文档处理结束时返回 None。"""
    chunk_model = CHUNK_MODELS[document_model]
    async with AsyncSessionLocal() as db:
        document = await db.scalar(select(document_model).where(
            document_model.id == document_id, document_model.index_status == 'pending',
        ).with_for_update())
        if document is None:  # 已删除，或已由其他 Worker 完成
            return None
        if document.embedding_model != embedding_signature():
            await queue_index(db, document)
        chunks = list((await db.scalars(select(chunk_model).where(
            chunk_model.doc_id == document_id, chunk_model.embedding.is_(None), chunk_model.chunk_index > position,
        ).order_by(chunk_model.chunk_index).limit(EMBEDDING_BATCH_SIZE))).all())
        vectors = await rag_service.embed_texts([chunk.content for chunk in chunks])
        for chunk, vector in zip(chunks, vectors):
            chunk.embedding = vector
        await db.flush()
        await _refresh_counts(db, document)
        # 整批都失败说明向量服务不可用，后面的批次不必再试
        finished = len(chunks) < EMBEDDING_BATCH_SIZE or not any(vector is not None for vector in vectors)
        if finished:
            complete = document.chunk_count and document.indexed_chunk_count == document.chunk_count
            document.index_status = 'ready' if complete else 'failed'
            document.index_error = None if complete else (
                f'已建立 {document.indexed_chunk_count}/{document.chunk_count} 个向量块，请检查向量服务配置后重建索引'
            )
        await db.commit()
        return None if finished else chunks[-1].chunk_index
