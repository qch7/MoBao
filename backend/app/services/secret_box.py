"""数据库敏感字段（用户 API Key）的对称加密。

密文格式为 ``enc:v1:<Fernet token>``；不带前缀的旧数据按明文读取，并在启动时统一加密。
"""
from __future__ import annotations

import logging
import os
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import String, text
from sqlalchemy.types import TypeDecorator

from app.config import BASE_DIR, settings

logger = logging.getLogger(__name__)

PREFIX = "enc:v1:"


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    if settings.DATA_ENCRYPTION_KEY:
        return Fernet(settings.DATA_ENCRYPTION_KEY.encode("ascii"))
    key_file = BASE_DIR / "data" / ".data_key"
    if key_file.is_file():
        stored = key_file.read_text(encoding="ascii").strip()
        if stored:
            return Fernet(stored.encode("ascii"))
    key_file.parent.mkdir(parents=True, exist_ok=True)
    key = Fernet.generate_key()
    key_file.write_bytes(key)
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    logger.warning("已生成数据加密密钥 %s，请妥善备份：丢失后已保存的 API Key 无法解密", key_file)
    return Fernet(key)


def encrypt(value: str) -> str:
    if not value or value.startswith(PREFIX):
        return value
    return PREFIX + _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(value: str) -> str:
    if not value or not value.startswith(PREFIX):
        return value
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode("ascii")).decode("utf-8")
    except InvalidToken:
        # 密钥被更换：不要把密文当成 Key 发给模型服务商，按未配置处理
        logger.error("API Key 解密失败（数据加密密钥可能已更换），该配置需要重新填写")
        return ""


class EncryptedString(TypeDecorator):
    """写入时加密、读取时解密的字符串列。"""

    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt(value) if isinstance(value, str) else value

    def process_result_value(self, value, dialect):
        return decrypt(value) if isinstance(value, str) else value


async def encrypt_legacy_api_keys(connection) -> int:
    """把旧版本明文保存的 API Key 就地加密，返回处理条数。"""
    rows = (await connection.execute(text(
        "SELECT id, api_key FROM user_api_keys WHERE api_key <> '' AND api_key NOT LIKE :prefix"
    ), {"prefix": PREFIX + "%"})).all()
    for row_id, plain in rows:
        await connection.execute(
            text("UPDATE user_api_keys SET api_key = :value WHERE id = :id"),
            {"value": encrypt(plain), "id": row_id},
        )
    if rows:
        logger.info("已加密 %d 条历史明文 API Key", len(rows))
    return len(rows)
