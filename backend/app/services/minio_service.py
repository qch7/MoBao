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

logger = logging.getLogger(__name__)


class MinioService:
    def __init__(self):
        self.client = None
        self.avatar_bucket = settings.MINIO_BUCKET_AVATAR
        self.files_bucket = settings.MINIO_BUCKET_FILES
        self.knowledge_bucket = settings.MINIO_BUCKET_KNOWLEDGE
        self._available = False
        self._init_client()

    def _init_client(self):
        """延迟初始化 MinIO 客户端"""
        try:
            self.client = Minio(
                endpoint=settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE,
            )
            self._init_buckets()
            self._available = True
        except Exception as e:
            logger.warning(f"MinIO connection failed, running in degraded mode: {e}")
            self._available = False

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
        """检查 MinIO 是否可用"""
        return self._available and self.client is not None

    async def upload_avatar(self, user_id: str, file: UploadFile) -> Optional[str]:
        """上传头像并返回文件访问 URL"""
        if not self.available:
            logger.warning("MinIO not available, avatar upload skipped")
            return None

        try:
            content = await file.read()
            file_size = len(content)

            ext = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
            object_name = f"{user_id}/{uuid.uuid4().hex}.{ext}"

            self.client.put_object(
                bucket_name=self.avatar_bucket,
                object_name=object_name,
                data=io.BytesIO(content),
                length=file_size,
                content_type=file.content_type
            )

            protocol = "https" if settings.MINIO_SECURE else "http"
            url = f"{protocol}://{settings.MINIO_ENDPOINT}/{self.avatar_bucket}/{object_name}"
            return url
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
            raise RuntimeError("MinIO service not available")

        try:
            self.client.put_object(
                bucket_name=bucket,
                object_name=object_name,
                data=io.BytesIO(content),
                length=len(content),
                content_type=content_type,
            )
            logger.info(f"Uploaded to MinIO: {bucket}/{object_name}")
            return object_name
        except Exception as e:
            logger.error(f"Error uploading file to MinIO: {e}")
            raise

    def download_file(self, bucket: str, object_name: str) -> bytes:
        """从 MinIO 下载文件，返回字节内容"""
        if not self.available:
            raise RuntimeError("MinIO service not available")

        try:
            response = self.client.get_object(bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except Exception as e:
            logger.error(f"Error downloading file from MinIO: {e}")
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
