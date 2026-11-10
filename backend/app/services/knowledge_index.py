"""索引版本与面向 API 的状态描述。"""
import hashlib

from app.config import settings


def embedding_signature():
    endpoint = (settings.EMBEDDING_BASE_URL or settings.LLM_BASE_URL).rstrip('/')
    identity = f'{endpoint}|{settings.EMBEDDING_MODEL}|{settings.EMBEDDING_DIMENSIONS}'
    return settings.EMBEDDING_MODEL + '@' + hashlib.sha256(identity.encode()).hexdigest()[:16]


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
