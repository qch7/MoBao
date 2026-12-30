import asyncio
import io
import os
import uuid
import logging
from datetime import timedelta
from typing import Optional
from minio import Minio
from minio.error import S3Error
from fastapi import UploadFile

from app.config import settings

_AVATAR_MAX_BYTES = 5 * 1024 * 1024
_AVATAR_FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"),
                   "GIF": ("gif", "image/gif"), "WEBP": ("webp", "image/webp")}


def _detect_avatar_image(content: bytes) -> tuple[str, str]:
    """按图片实际内容（而不是文件名或客户端声明的类型）确定扩展名和 Content-Type。"""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(content)) as image:
            image_format = image.format
            image.verify()
    except Image.DecompressionBombError:
        raise ValueError("头像图片尺寸过大，请缩小后重试")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise ValueError("头像只支持 JPG / PNG / GIF / WebP 图片")
    if image_format not in _AVATAR_FORMATS:
        raise ValueError("头像只支持 JPG / PNG / GIF / WebP 图片")
    return _AVATAR_FORMATS[image_format]


def public_storage_base() -> str:
    """浏览器访问公开桶（头像）的地址前缀；反向代理部署时配置为 /storage 之类的同源路径。"""
    if settings.MINIO_PUBLIC_BASE_URL:
        return settings.MINIO_PUBLIC_BASE_URL.rstrip("/")
    protocol = "https" if settings.MINIO_SECURE else "http"
    return f"{protocol}://{settings.MINIO_ENDPOINT}"

logger = logging.getLogger(__name__)


class StorageUnavailableError(RuntimeError):
    """MinIO 未启动或连不上。路由层据此返回 503 和明确的提示，而不是泄露底层连接错误。"""


def storage_unavailable_message() -> str:
    return (
        f"文件存储服务（MinIO）不可用：请确认 MinIO 已启动，"
        f"并检查 .env 中的 MINIO_ENDPOINT（当前为 {settings.MINIO_ENDPOINT}）"
    )


def _is_connection_error(exc: Exception) -> bool:
    import urllib3

    return not isinstance(exc, S3Error) and isinstance(
        exc, (urllib3.exceptions.HTTPError, ConnectionError, TimeoutError)
    )


class MinioService:
    def __init__(self):
        self.client = None
        self.avatar_bucket = settings.MINIO_BUCKET_AVATAR
        self.files_bucket = settings.MINIO_BUCKET_FILES
        self.knowledge_bucket = settings.MINIO_BUCKET_KNOWLEDGE
        self._available = False
        self._last_probe = 0.0
        self._init_client()

    def _probe(self) -> bool:
        """快速探测 MinIO 端口是否可连（避免 SDK 在连接被拒时反复重试，拖慢启动几分钟）。"""
        import socket
        import time

        self._last_probe = time.monotonic()
        host, _, port = settings.MINIO_ENDPOINT.rpartition(":")
        if not host:
            host, port = settings.MINIO_ENDPOINT, ("443" if settings.MINIO_SECURE else "80")
        try:
            with socket.create_connection((host, int(port)), timeout=1.5):
                return True
        except (OSError, ValueError):
            return False

    def _init_client(self):
        """初始化 MinIO 客户端；服务未启动时进入降级模式，之后按需重新探测。"""
        try:
            self.client = Minio(
                endpoint=settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE,
            )
        except Exception as e:
            logger.warning(f"MinIO client init failed, running in degraded mode: {e}")
            self._available = False
            return

        if not self._probe():
            logger.warning(
                "MinIO（%s）未启动或无法连接：文件上传、知识库文档和头像功能暂不可用；"
                "启动 MinIO 后无需重启后端，会自动恢复",
                settings.MINIO_ENDPOINT,
            )
            self._available = False
            return

        self._init_buckets()
        self._available = True

    def _init_buckets(self):
        """初始化 MinIO 桶，不存在则创建"""
        if not self.client:
            return

        public_buckets = [self.avatar_bucket]
        private_buckets = [self.files_bucket, self.knowledge_bucket]

        for bucket in public_buckets:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"Created MinIO bucket: {bucket}")

                    import json
                    policy = {
                        "Version": "2012-10-17",
                        "Statement": [
                            {
                                "Effect": "Allow",
                                "Principal": {"AWS": ["*"]},
                                "Action": ["s3:GetObject"],
                                "Resource": [f"arn:aws:s3:::{bucket}/*"]
                            }
                        ]
                    }
                    self.client.set_bucket_policy(bucket, json.dumps(policy))
                    logger.info(f"Set public read policy for bucket: {bucket}")
            except Exception as e:
                logger.warning(f"Could not initialize MinIO bucket {bucket}: {e}")

        for bucket in private_buckets:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"Created MinIO bucket (private): {bucket}")
            except Exception as e:
                logger.warning(f"Could not initialize MinIO bucket {bucket}: {e}")

    @property
    def available(self) -> bool:
        """检查 MinIO 是否可用；降级状态下每 30 秒最多重新探测一次，MinIO 启动后自动恢复。"""
        import time

        if self.client is None:
            return False
        if not self._available and time.monotonic() - self._last_probe > 30 and self._probe():
            logger.info("MinIO 已可连接，初始化存储桶并恢复文件存储功能")
            self._init_buckets()
            self._available = True
        return self._available

    async def upload_avatar(self, user_id: str, file: UploadFile) -> Optional[str]:
        """上传头像并返回文件访问 URL"""
        if not self.available:
            logger.warning("MinIO not available, avatar upload skipped")
            return None

        # 头像桶公开可读，若允许任意类型就能借同源地址托管 HTML/SVG 脚本，必须只收真实图片
        content = await file.read(_AVATAR_MAX_BYTES + 1)
        if len(content) > _AVATAR_MAX_BYTES:
            raise ValueError("头像图片不能超过 5 MB")
        ext, content_type = _detect_avatar_image(content)

        try:
            object_name = f"{user_id}/{uuid.uuid4().hex}.{ext}"

            self.client.put_object(
                bucket_name=self.avatar_bucket,
                object_name=object_name,
                data=io.BytesIO(content),
                length=len(content),
                content_type=content_type,
            )
            return f"{public_storage_base()}/{self.avatar_bucket}/{object_name}"
        except Exception as e:
            logger.error(f"Error uploading avatar to MinIO: {e}")
            return None

    def upload_file(
        self,
        bucket: str,
        object_name: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        """上传文件到指定桶，返回 object_name"""
        if not self.available:
            raise StorageUnavailableError(storage_unavailable_message())

        def _put():
            self.client.put_object(
                bucket_name=bucket,
                object_name=object_name,
                data=io.BytesIO(content),
                length=len(content),
                content_type=content_type,
            )

        try:
            try:
                _put()
            except S3Error as e:
                # MinIO 晚于后端启动时，启动阶段没能建桶；此处补建后重试一次
                if e.code != "NoSuchBucket":
                    raise
                logger.warning("MinIO bucket %s 不存在，尝试创建后重试", bucket)
                self._init_buckets()
                _put()
            logger.info(f"Uploaded to MinIO: {bucket}/{object_name}")
            return object_name
        except Exception as e:
            logger.error(f"Error uploading file to MinIO: {e}")
            if _is_connection_error(e):
                raise StorageUnavailableError(storage_unavailable_message()) from e
            raise

    def download_file(self, bucket: str, object_name: str) -> bytes:
        """从 MinIO 下载文件，返回字节内容"""
        if not self.available:
            raise StorageUnavailableError(storage_unavailable_message())

        try:
            response = self.client.get_object(bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except Exception as e:
            logger.error(f"Error downloading file from MinIO: {e}")
            if _is_connection_error(e):
                raise StorageUnavailableError(storage_unavailable_message()) from e
            raise

    def delete_file(self, bucket: str, object_name: str):
        """从 MinIO 删除文件"""
        if not self.available:
            logger.warning("MinIO not available, delete operation skipped")
            return

        try:
            self.client.remove_object(bucket, object_name)
            logger.info(f"Deleted from MinIO: {bucket}/{object_name}")
        except Exception as e:
            logger.error(f"Error deleting file from MinIO: {e}")
            raise

    async def upload_file_from_path(
        self,
        local_path: str,
        bucket: str,
        object_name: str,
        content_type: Optional[str] = None,
        presign_days: int = 7,
    ) -> dict:
        """从本地路径上传文件到 MinIO，返回 {bucket, object, url}。

        minio SDK 是同步的，在 async 函数中必须用 asyncio.to_thread 包装，
        避免阻塞事件循环。
        """
        if not self.available:
            raise RuntimeError("MinIO service not available")

        await asyncio.to_thread(
            self.client.fput_object,
            bucket,
            object_name,
            local_path,
            content_type or "application/octet-stream",
        )
        url = await asyncio.to_thread(
            self.client.presigned_get_object,
            bucket,
            object_name,
            timedelta(days=presign_days),
        )
        logger.info("Uploaded local file to MinIO: %s/%s", bucket, object_name)
        return {"bucket": bucket, "object": object_name, "url": url}


minio_service = MinioService()
