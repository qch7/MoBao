"""知识库管理 API（pgvector 版 + MinIO 存储）"""
import asyncio
import os
import uuid
import tempfile
import secrets
import string
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete

from app.routers.path_ids import reject_malformed_ids
from app.entity.db import (
    DBUser,
    DBKnowledgeDocument,
    DBKnowledgeChunk,
    DBPersonalLibrary,
    DBPersonalLibraryDocument,
    DBPersonalLibraryChunk,
)
from app.agents.services.rag_service import rag_service
from app.agents.services.file_parser_service import file_parser_service
from app.services.auth_service import get_current_user
from app.services.storage_cleanup import lock_storage_object, schedule_cleanup
from app.services.knowledge_index import index_state
from app.config import settings
from app.services.upload_utils import read_upload_limited, safe_ext
from app.services.minio_service import StorageUnavailableError, storage_unavailable_message
from app.database import get_db

router = APIRouter(prefix="/api/knowledge", tags=["知识库管理"], dependencies=[Depends(reject_malformed_ids)])


def generate_share_code(length: int = 8) -> str:
    chars = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(chars) for _ in range(length))


# ─── 系统知识库 API ─────────────────────────────────────────

@router.post("/system/upload")
async def upload_system_document(
    file: UploadFile = File(...),
    description: str = Form(""),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传系统知识库文档（仅管理员）"""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="只有管理员可以上传系统知识库")

    try:
        from app.services.minio_service import minio_service
        # 存储不可用时尽早返回，免得用户等文件解析完才看到错误
        if not await asyncio.to_thread(lambda: minio_service.available):
            raise StorageUnavailableError(storage_unavailable_message())

        content = await read_upload_limited(file)
        doc_id = str(uuid.uuid4())
        ext = safe_ext(file.filename)

        tmp_path = os.path.join(tempfile.gettempdir(), f"{doc_id}{ext}")
        with open(tmp_path, "wb") as f:
            f.write(content)

        file_type = file_parser_service.detect_file_type(file.filename)
        text_content = await file_parser_service.parse_file(tmp_path, file_type)

        object_name = f"system/{doc_id}{ext}"
        await asyncio.to_thread(
            minio_service.upload_file,
            bucket=minio_service.knowledge_bucket,
            object_name=object_name,
            content=content,
            content_type=file.content_type or "application/octet-stream",
        )

        if os.path.exists(tmp_path):
            os.remove(tmp_path)

        db_doc = DBKnowledgeDocument(
            id=uuid.UUID(doc_id),
            filename=file.filename,
            description=description,
            file_path=object_name,
        )
        db.add(db_doc)
        await db.flush()

        chunk_count = await rag_service.add_system_document(
            db=db,
            doc_id=doc_id,
            text_content=text_content,
            metadata={"filename": file.filename, "description": description},
        )

        db_doc.chunk_count = chunk_count
        await db.flush()

        return {
            "doc_id": doc_id,
            "filename": file.filename,
            "chunk_count": chunk_count,
            "text_preview": text_content[:300] + "..." if len(text_content) > 300 else text_content,
            **index_state(db_doc),
            "message": "文档与索引已保存" if db_doc.index_status == 'ready' else "文档已保存，向量索引未完成，请重建索引",
        }
    except HTTPException:
        raise
    except StorageUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@router.get("/system/documents")
async def list_system_documents(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取系统知识库文档列表"""
    result = await db.execute(
        select(DBKnowledgeDocument).order_by(DBKnowledgeDocument.created_at.desc())
    )
    documents = result.scalars().all()

    return {
        "documents": [
            {
                "id": str(doc.id),
                "filename": doc.filename,
                "description": doc.description,
                "chunk_count": doc.chunk_count,
                **index_state(doc),
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
            for doc in documents
        ]
    }


@router.delete("/system/{doc_id}")
async def delete_system_document(
    doc_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除系统知识库文档（仅管理员）"""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="只有管理员可以删除系统知识库")

    from app.services.minio_service import minio_service

    result = await db.execute(
        select(DBKnowledgeDocument).where(DBKnowledgeDocument.id == doc_id)
    )
    db_doc = result.scalar_one_or_none()
    if not db_doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    if db_doc.file_path:
        await lock_storage_object(db, settings.MINIO_BUCKET_KNOWLEDGE, db_doc.file_path)
        await schedule_cleanup(db, settings.MINIO_BUCKET_KNOWLEDGE, db_doc.file_path)

    await db.delete(db_doc)
    await db.flush()

    return {"message": f"文档 {doc_id} 已删除"}


@router.post("/system/{doc_id}/reindex")
async def reindex_system_document(
    doc_id: uuid.UUID, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="只有管理员可以重建系统索引")
    document = await db.scalar(select(DBKnowledgeDocument).where(DBKnowledgeDocument.id == doc_id).with_for_update())
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    await rag_service.reindex_document(db, document, DBKnowledgeChunk)
    return {"doc_id": str(document.id), **index_state(document)}


@router.post("/personal/documents/{doc_id}/reindex")
async def reindex_personal_document(
    doc_id: uuid.UUID, user: DBUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    document = await db.scalar(select(DBPersonalLibraryDocument).where(
        DBPersonalLibraryDocument.id == doc_id, DBPersonalLibraryDocument.user_id == user.id,
    ).with_for_update())
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    await rag_service.reindex_document(db, document, DBPersonalLibraryChunk)
    return {"doc_id": str(document.id), **index_state(document)}


# ─── 个人知识库 API ─────────────────────────────────────────

@router.post("/personal/libraries")
async def create_personal_library(
    name: str = Form(...),
    description: str = Form(""),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建个人知识库"""
    library = DBPersonalLibrary(
        user_id=user.id,
        name=name,
        description=description,
    )
    db.add(library)
    await db.flush()
    await db.refresh(library)

    return {
        "id": str(library.id),
        "name": library.name,
        "description": library.description,
        "is_default": library.is_default,
        "created_at": library.created_at.isoformat() if library.created_at else None,
    }


@router.get("/personal/libraries")
async def list_personal_libraries(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取用户的个人知识库列表"""
    result = await db.execute(
        select(DBPersonalLibrary)
        .where(DBPersonalLibrary.user_id == user.id)
        .order_by(DBPersonalLibrary.created_at.desc())
    )
    libraries = result.scalars().all()

    libraries_data = []
    for lib in libraries:
        doc_result = await db.execute(
            select(func.count(DBPersonalLibraryDocument.id)).where(
                DBPersonalLibraryDocument.library_id == lib.id
            )
        )
        doc_count = doc_result.scalar() or 0

        libraries_data.append({
            "id": str(lib.id),
            "name": lib.name,
            "description": lib.description,
            "is_default": lib.is_default,
            "share_code": lib.share_code,
            "document_count": doc_count,
            "created_at": lib.created_at.isoformat() if lib.created_at else None,
        })

    return {"libraries": libraries_data}


@router.put("/personal/libraries/{library_id}")
async def update_personal_library(
    library_id: str,
    name: str = Form(None),
    description: str = Form(None),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新个人知识库信息"""
    result = await db.execute(
        select(DBPersonalLibrary).where(
            DBPersonalLibrary.id == library_id,
            DBPersonalLibrary.user_id == user.id,
        )
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="知识库不存在")

    if name is not None:
        library.name = name
    if description is not None:
        library.description = description

    await db.flush()
    return {"message": "更新成功"}


@router.delete("/personal/libraries/{library_id}")
async def delete_personal_library(
    library_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除个人知识库（级联删除所有文档）"""
    result = await db.execute(
        select(DBPersonalLibrary).where(
            DBPersonalLibrary.id == library_id,
            DBPersonalLibrary.user_id == user.id,
        )
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="知识库不存在")

    documents = list((await db.scalars(select(DBPersonalLibraryDocument).where(
        DBPersonalLibraryDocument.library_id == library.id,
    ))).all())
    for document in sorted(documents, key=lambda item: item.file_path):
        await lock_storage_object(db, settings.MINIO_BUCKET_KNOWLEDGE, document.file_path)
        await schedule_cleanup(db, settings.MINIO_BUCKET_KNOWLEDGE, document.file_path)
    await db.delete(library)
    await db.flush()

    return {"message": f"知识库 {library_id} 及其所有文档已删除"}


@router.post("/personal/libraries/{library_id}/documents")
async def upload_personal_document(
    library_id: str,
    file: UploadFile = File(...),
    description: str = Form(""),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传文档到个人知识库"""
    result = await db.execute(
        select(DBPersonalLibrary).where(
            DBPersonalLibrary.id == library_id,
            DBPersonalLibrary.user_id == user.id,
        )
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="知识库不存在")

    try:
        from app.services.minio_service import minio_service
        # 存储不可用时尽早返回，免得用户等文件解析完才看到错误
        if not await asyncio.to_thread(lambda: minio_service.available):
            raise StorageUnavailableError(storage_unavailable_message())

        content = await read_upload_limited(file)
        doc_id = str(uuid.uuid4())
        ext = safe_ext(file.filename)

        tmp_path = os.path.join(tempfile.gettempdir(), f"{doc_id}{ext}")
        with open(tmp_path, "wb") as f:
            f.write(content)

        file_type = file_parser_service.detect_file_type(file.filename)
        text_content = await file_parser_service.parse_file(tmp_path, file_type)

        object_name = f"personal/{user.id}/{library_id}/{doc_id}{ext}"
        await asyncio.to_thread(
            minio_service.upload_file,
            bucket=minio_service.knowledge_bucket,
            object_name=object_name,
            content=content,
            content_type=file.content_type or "application/octet-stream",
        )

        if os.path.exists(tmp_path):
            os.remove(tmp_path)

        db_doc = DBPersonalLibraryDocument(
            id=uuid.UUID(doc_id),
            library_id=library.id,
            user_id=user.id,
            filename=file.filename,
            description=description,
            file_path=object_name,
        )
        db.add(db_doc)
        await db.flush()

        chunk_count = await rag_service.add_personal_document(
            db=db,
            doc_id=doc_id,
            text_content=text_content,
            metadata={
                "filename": file.filename,
                "description": description,
                "library_id": library_id,
                "library_name": library.name,
            },
        )

        db_doc.chunk_count = chunk_count
        await db.flush()

        return {
            "doc_id": doc_id,
            "filename": file.filename,
            "chunk_count": chunk_count,
            "text_preview": text_content[:300] + "..." if len(text_content) > 300 else text_content,
            **index_state(db_doc),
            "message": "文档与索引已保存" if db_doc.index_status == 'ready' else "文档已保存，向量索引未完成，请重建索引",
        }
    except HTTPException:
        raise
    except StorageUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@router.get("/personal/libraries/{library_id}/documents")
async def list_personal_documents(
    library_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取个人知识库中的文档列表"""
    result = await db.execute(
        select(DBPersonalLibrary).where(
            DBPersonalLibrary.id == library_id,
            DBPersonalLibrary.user_id == user.id,
        )
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="知识库不存在")

    doc_result = await db.execute(
        select(DBPersonalLibraryDocument)
        .where(DBPersonalLibraryDocument.library_id == library_id)
        .order_by(DBPersonalLibraryDocument.created_at.desc())
    )
    documents = doc_result.scalars().all()

    return {
        "library_name": library.name,
        "documents": [
            {
                "id": str(doc.id),
                "filename": doc.filename,
                "description": doc.description,
                "chunk_count": doc.chunk_count,
                **index_state(doc),
                "created_at": doc.created_at.isoformat() if doc.created_at else None,
            }
            for doc in documents
        ],
    }


@router.delete("/personal/documents/{doc_id}")
async def delete_personal_document(
    doc_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除个人知识库文档"""
    from app.services.minio_service import minio_service

    result = await db.execute(
        select(DBPersonalLibraryDocument).where(
            DBPersonalLibraryDocument.id == doc_id,
            DBPersonalLibraryDocument.user_id == user.id,
        )
    )
    db_doc = result.scalar_one_or_none()
    if not db_doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    if db_doc.file_path:
        await lock_storage_object(db, settings.MINIO_BUCKET_KNOWLEDGE, db_doc.file_path)
        await schedule_cleanup(db, settings.MINIO_BUCKET_KNOWLEDGE, db_doc.file_path)

    await db.delete(db_doc)
    await db.flush()

    return {"message": f"文档 {doc_id} 已删除"}


# ─── 搜索 API ─────────────────────────────────────────

@router.get("/search")
async def search_knowledge(
    query: str,
    top_k: int = Query(5, ge=1, le=20),
    library_id: str = Query(None, description="指定个人知识库ID"),
    include_system: bool = Query(True, description="是否包含系统知识库"),
    include_personal: bool = Query(True, description="是否包含个人知识库"),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """搜索知识库"""
    results = await rag_service.search(
        db=db,
        query=query,
        top_k=top_k,
        user_id=str(user.id),
        library_id=library_id,
        include_system=include_system,
        include_personal=include_personal,
    )
    return {"query": query, "results": results}


# ─── 统计 API ─────────────────────────────────────────

@router.get("/stats")
async def get_knowledge_stats(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取知识库统计信息"""
    system_stats = await rag_service.get_system_stats(db)
    personal_stats = await rag_service.get_personal_stats(db, str(user.id))

    return {
        "system": system_stats,
        "personal": personal_stats,
    }


# ─── 分享 API ─────────────────────────────────────────

@router.post("/personal/libraries/{library_id}/share")
async def generate_library_share_code(
    library_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生成知识库分享码"""
    result = await db.execute(
        select(DBPersonalLibrary).where(
            DBPersonalLibrary.id == library_id,
            DBPersonalLibrary.user_id == user.id,
        )
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="知识库不存在")

    if library.share_code:
        return {"share_code": library.share_code}

    share_code = generate_share_code()
    while True:
        existing = await db.execute(
            select(DBPersonalLibrary).where(DBPersonalLibrary.share_code == share_code)
        )
        if not existing.scalar_one_or_none():
            break
        share_code = generate_share_code()

    library.share_code = share_code
    await db.commit()
    return {"share_code": share_code}


@router.delete("/personal/libraries/{library_id}/share")
async def revoke_library_share_code(
    library_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """撤销知识库分享码"""
    result = await db.execute(
        select(DBPersonalLibrary).where(
            DBPersonalLibrary.id == library_id,
            DBPersonalLibrary.user_id == user.id,
        )
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="知识库不存在")

    library.share_code = None
    await db.commit()
    return {"message": "分享码已撤销"}


@router.get("/personal/preview/{share_code}")
async def preview_shared_library(
    share_code: str,
    db: AsyncSession = Depends(get_db),
):
    """预览分享的知识库（无需登录）"""
    result = await db.execute(
        select(DBPersonalLibrary).where(DBPersonalLibrary.share_code == share_code)
    )
    library = result.scalar_one_or_none()
    if not library:
        raise HTTPException(status_code=404, detail="分享码无效或已过期")

    doc_result = await db.execute(
        select(DBPersonalLibraryDocument)
        .where(DBPersonalLibraryDocument.library_id == library.id)
        .order_by(DBPersonalLibraryDocument.created_at)
    )
    documents = doc_result.scalars().all()

    return {
        "name": library.name,
        "description": library.description,
        "document_count": len(documents),
        "documents": [
            {
                "id": str(doc.id),
                "filename": doc.filename,
                "chunk_count": doc.chunk_count,
                **index_state(doc),
            }
            for doc in documents
        ],
    }


@router.post("/personal/import/{share_code}")
async def import_shared_library(
    share_code: str,
    name: Optional[str] = Form(default=None),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """导入分享的知识库（复制到自己的知识库）"""
    result = await db.execute(
        select(DBPersonalLibrary).where(DBPersonalLibrary.share_code == share_code)
    )
    source_library = result.scalar_one_or_none()
    if not source_library:
        raise HTTPException(status_code=404, detail="分享码无效或已过期")

    library_name = name.strip() if name else None
    new_library = DBPersonalLibrary(
        user_id=user.id,
        name=library_name or f"{source_library.name}（导入）",
        description=source_library.description,
    )
    db.add(new_library)
    await db.flush()

    doc_result = await db.execute(
        select(DBPersonalLibraryDocument)
        .where(DBPersonalLibraryDocument.library_id == source_library.id)
        .order_by(DBPersonalLibraryDocument.created_at)
    )
    source_documents = doc_result.scalars().all()

    for source_doc in sorted(source_documents, key=lambda item: item.file_path):
        await lock_storage_object(db, settings.MINIO_BUCKET_KNOWLEDGE, source_doc.file_path)
        source_doc = await db.scalar(select(DBPersonalLibraryDocument).where(
            DBPersonalLibraryDocument.id == source_doc.id,
        ).with_for_update().execution_options(populate_existing=True))
        if source_doc is None:
            raise HTTPException(status_code=409, detail="源文档已变更，请重新导入")
        new_doc = DBPersonalLibraryDocument(
            library_id=new_library.id,
            user_id=user.id,
            filename=source_doc.filename,
            description=source_doc.description,
            file_path=source_doc.file_path,
            chunk_count=source_doc.chunk_count,
            indexed_chunk_count=source_doc.indexed_chunk_count,
            index_status=source_doc.index_status,
            index_error=source_doc.index_error,
            embedding_model=source_doc.embedding_model,
        )
        db.add(new_doc)
        await db.flush()

        chunk_result = await db.execute(
            select(DBPersonalLibraryChunk)
            .where(DBPersonalLibraryChunk.doc_id == source_doc.id)
            .order_by(DBPersonalLibraryChunk.chunk_index)
        )
        source_chunks = chunk_result.scalars().all()

        for source_chunk in source_chunks:
            new_chunk = DBPersonalLibraryChunk(
                doc_id=new_doc.id,
                chunk_index=source_chunk.chunk_index,
                content=source_chunk.content,
                embedding=source_chunk.embedding,
                metadata_=source_chunk.metadata_,
            )
            db.add(new_chunk)

    await db.commit()
    return {
        "message": "导入成功",
        "library": {
            "id": str(new_library.id),
            "name": new_library.name,
            "document_count": len(source_documents),
        },
    }
