"""向量模型的标识：接口、模型或维度变化后，旧向量不能与新向量混用。"""
import hashlib

from app.config import settings


def embedding_signature():
    endpoint = (settings.EMBEDDING_BASE_URL or settings.LLM_BASE_URL).rstrip('/')
    identity = f'{endpoint}|{settings.EMBEDDING_MODEL}|{settings.EMBEDDING_DIMENSIONS}'
    return settings.EMBEDDING_MODEL + '@' + hashlib.sha256(identity.encode()).hexdigest()[:16]
