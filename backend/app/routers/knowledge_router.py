"""知识库管理 API（pgvector 版 + MinIO 存储）"""
import os
import uuid
import tempfile
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete

from app.entity.db import DBKnowledgeDocument, DBKnowledgeChunk, DBUser
from app.agents.services.rag_service import rag_service
from app.agents.services.file_parser_service import file_parser_service
from app.services.auth_service import get_current_user
from app.config import settings
from app.database import get_db

router = APIRouter(prefix="/api/knowledge", tags=["知识库管理"])


@router.post("/upload")
async def upload_knowledge(
    file: UploadFile = File(...),
    description: str = Form(""),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传知识库资料"""
    try:
        from app.services.minio_service import minio_service

        # 读取文件内容
        content = await file.read()
        doc_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1]

        # 先保存到本地临时文件，供解析器使用
        tmp_path = os.path.join(tempfile.gettempdir(), f"{doc_id}{ext}")
        with open(tmp_path, "wb") as f:
            f.write(content)

        # 解析文件内容
        file_type = file_parser_service.detect_file_type(file.filename)
        text_content = await file_parser_service.parse_file(tmp_path, file_type)

        # 上传到 MinIO
        object_name = f"{user.id}/{doc_id}{ext}"
        minio_service.upload_file(
            bucket=minio_service.knowledge_bucket,
            object_name=object_name,
            content=content,
            content_type=file.content_type or "application/octet-stream",
        )

        # 删除本地临时文件
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

        # 创建文档元数据记录（file_path 存 MinIO object_name）
        db_doc = DBKnowledgeDocument(
            id=uuid.UUID(doc_id),
            user_id=user.id,
            filename=file.filename,
            description=description,
            file_path=object_name,
        )
        db.add(db_doc)
        await db.flush()

        # 分块 + embedding 写入 knowledge_chunks（pgvector）
        chunk_count = await rag_service.add_document(
            db=db,
            doc_id=doc_id,
            text_content=text_content,
            metadata={"filename": file.filename, "description": description},
        )

        # 更新 chunk_count
        db_doc.chunk_count = chunk_count
        await db.flush()

        return {
            "doc_id": doc_id,
            "filename": file.filename,
            "chunk_count": chunk_count,
            "text_preview": text_content[:300] + "..." if len(text_content) > 300 else text_content,
            "message": f"知识库资料上传成功，已分割为{chunk_count}个文本块",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"知识库上传失败: {str(e)}")


@router.get("/search")
async def search_knowledge(
    query: str, top_k: int = 5, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    """搜索知识库"""
    results = await rag_service.search(db, query, top_k)
    return {"query": query, "results": results}


@router.get("/stats")
async def knowledge_stats(user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """知识库统计信息"""
    doc_result = await db.execute(select(func.count(DBKnowledgeDocument.id)))
    doc_count = doc_result.scalar() or 0

    chunk_stats = await rag_service.get_stats(db)

    return {
        "total_documents": doc_count,
        "total_chunks": chunk_stats.get("total_chunks", 0),
    }


@router.delete("/{doc_id}")
async def delete_knowledge(doc_id: str, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """删除知识库文档（级联删除向量块 + MinIO 文件）"""
    from app.services.minio_service import minio_service

    result = await db.execute(
        select(DBKnowledgeDocument).where(DBKnowledgeDocument.id == doc_id)
    )
    db_doc = result.scalar_one_or_none()
    if not db_doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    # 从 MinIO 删除文件
    if db_doc.file_path:
        try:
            minio_service.delete_file(minio_service.knowledge_bucket, db_doc.file_path)
        except Exception as e:
            # 文件删除失败不阻塞数据库记录删除
            import logging
            logging.getLogger(__name__).warning(f"MinIO 文件删除失败: {e}")

    # 删除文档记录（chunks 通过 CASCADE 自动删除）
    await db.delete(db_doc)
    await db.flush()

    return {"message": f"文档 {doc_id} 及其向量块已删除"}
