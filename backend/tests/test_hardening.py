"""公网防护与稳定性回归：限流、注册开关、生成配额、模型地址校验、API Key 加密、Node 策略、Worker 并发。"""
import asyncio
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from sqlalchemy import select, text

import test_generation_tasks
from app.agents.services import node_sandbox
from app.config import settings
from app.entity.db import DBChatSession, DBUserApiKey
from app.routers import auth_router, profile_router
from app.services import generation_tasks as tasks
from app.services import rate_limit
from app.services.secret_box import PREFIX, encrypt_legacy_api_keys
from app.workers import courseware as worker


class ApiHardeningTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests("test_concurrent_submissions_share_one_active_task")
        await self.case.asyncSetUp()
        app = self.case.client._transport.app
        app.include_router(auth_router.router)
        app.include_router(profile_router.router)
        limiter = rate_limit.SlidingWindowLimiter()
        self.patches = [
            patch.object(rate_limit, "auth_limiter", limiter),
            patch.object(auth_router, "auth_limiter", limiter),
        ]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()
        await self.case.asyncTearDown()

    async def test_login_locks_after_repeated_failures(self):
        client = self.case.client
        with patch.object(settings, "LOGIN_MAX_FAILURES", 2):
            for _ in range(2):
                response = await client.post("/api/auth/login", json={"username": "teacher", "password": "wrong-password"})
                self.assertEqual(response.status_code, 401)
            response = await client.post("/api/auth/login", json={"username": "teacher", "password": "wrong-password"})
            self.assertEqual(response.status_code, 429)
            self.assertIn("Retry-After", response.headers)
            # 其他用户名不受该用户名的锁定影响
            response = await client.post("/api/auth/login", json={"username": "other_teacher", "password": "wrong-password"})
            self.assertEqual(response.status_code, 401)

    async def test_registration_switch_and_ip_limit(self):
        client = self.case.client
        body = {"username": "new_teacher", "password": "long-enough-password"}
        with patch.object(settings, "ALLOW_REGISTRATION", False):
            self.assertEqual((await client.post("/api/auth/register", json=body)).status_code, 403)
        with patch.object(settings, "REGISTER_MAX_PER_IP", 1):
            self.assertEqual((await client.post("/api/auth/register", json=body)).status_code, 200)
            second = {"username": "another_teacher", "password": "long-enough-password"}
            self.assertEqual((await client.post("/api/auth/register", json=second)).status_code, 429)

    async def test_daily_generation_quota(self):
        async with self.case.factory() as db:
            extra = DBChatSession(
                user_id=self.case.user.id, title="另一份备课",
                teaching_intent={"subject": "数学", "topic": "小数", "is_complete": True},
            )
            db.add(extra)
            await db.commit()
        with patch.object(settings, "GENERATION_DAILY_LIMIT_PER_USER", 1):
            await self.case.create_task()
            response = await self.case.client.post(
                "/api/courseware/tasks", json={**self.case.payload, "session_id": str(extra.id)}, headers=self.case.headers,
            )
            self.assertEqual(response.status_code, 429, response.text)

    async def test_model_base_url_must_be_public_and_key_is_encrypted(self):
        client, headers = self.case.client, self.case.headers
        body = {"provider": "other", "provider_name": "本地", "api_key": "sk-synthetic-secret-123456",
                "base_url": "http://127.0.0.1:11434/v1", "model_name": "local-model"}
        response = await client.post("/api/profile/api-keys", json=body, headers=headers)
        self.assertEqual(response.status_code, 400, response.text)
        with patch.object(settings, "ALLOW_PRIVATE_MODEL_ENDPOINTS", True):
            response = await client.post("/api/profile/api-keys", json=body, headers=headers)
        self.assertEqual(response.status_code, 201, response.text)

        async with self.case.factory() as db:
            raw = await db.scalar(text("SELECT api_key FROM user_api_keys"))
            self.assertTrue(raw.startswith(PREFIX))
            self.assertNotIn("synthetic-secret", raw)
            stored = await db.scalar(select(DBUserApiKey))
            self.assertEqual(stored.api_key, "sk-synthetic-secret-123456")

    async def test_legacy_plaintext_keys_are_encrypted_in_place(self):
        async with self.case.engine.begin() as connection:
            await connection.execute(text(
                "INSERT INTO user_api_keys (id, user_id, provider, provider_name, api_key, base_url, model_name, "
                "model_type, config_type, notes, is_active, created_at, updated_at) VALUES (:id, :user, 'other', '旧配置', 'sk-legacy-plain', "
                "'https://api.example.com/v1', 'm', 'text', 'default', '', true, NOW(), NOW())"
            ), {"id": uuid.uuid4(), "user": self.case.user.id})
            self.assertEqual(await encrypt_legacy_api_keys(connection), 1)
            self.assertEqual(await encrypt_legacy_api_keys(connection), 0)
        async with self.case.factory() as db:
            self.assertEqual((await db.scalar(select(DBUserApiKey))).api_key, "sk-legacy-plain")


class NodePolicyTests(unittest.TestCase):
    def test_old_node_refused_unless_explicitly_allowed(self):
        self.assertIsNotNone(node_sandbox.node_policy_problem(18))
        with patch.object(settings, "PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION", False):
            self.assertIsNotNone(node_sandbox.node_policy_problem(22))
        with patch.object(settings, "PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION", True):
            self.assertIsNone(node_sandbox.node_policy_problem(22))
        self.assertIsNone(node_sandbox.node_policy_problem(25))


class WorkerStabilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_lost_progress_ownership_stops_task_without_killing_worker(self):
        async def execute(_task):
            try:
                raise tasks.TaskOwnershipLost("任务已被删除")
            except tasks.TaskOwnershipLost as exc:
                raise tasks.ProgressPersistenceLost("无法保存任务进度") from exc

        task = type("Task", (), {"id": uuid.uuid4(), "worker_id": uuid.uuid4()})()
        recover = AsyncMock()
        with patch.object(tasks, "_execute_task", execute), \
                patch.object(tasks, "_heartbeat", lambda *_: asyncio.sleep(3600)), \
                patch.object(tasks, "recover_tasks", recover):
            await tasks.run_task(task)  # 不应抛出 CancelledError
        recover.assert_not_awaited()

    async def test_progress_storage_outage_requeues_task(self):
        async def execute(_task):
            try:
                raise OSError("数据库暂时不可用")
            except OSError as exc:
                raise tasks.ProgressPersistenceLost("无法保存任务进度") from exc

        task = type("Task", (), {"id": uuid.uuid4(), "worker_id": uuid.uuid4()})()
        recover = AsyncMock()
        with patch.object(tasks, "_execute_task", execute), \
                patch.object(tasks, "_heartbeat", lambda *_: asyncio.sleep(3600)), \
                patch.object(tasks, "recover_tasks", recover):
            await tasks.run_task(task)
        recover.assert_awaited_once()

    async def test_worker_runs_tasks_concurrently(self):
        claimed = [object(), object(), None]
        started, release = [], asyncio.Event()

        async def run(task):
            started.append(task)
            await release.wait()

        with patch.object(worker, "recover_tasks", AsyncMock()), \
                patch.object(worker, "process_storage_cleanup", AsyncMock()), \
                patch.object(worker, "index_next_document", AsyncMock(return_value=False)), \
                patch.object(worker, "claim_task", AsyncMock(side_effect=lambda _id: claimed.pop(0) if claimed else None)), \
                patch.object(worker, "run_task", run), \
                patch.object(worker, "engine", Mock(dispose=AsyncMock())):
            serving = asyncio.create_task(worker.serve(uuid.uuid4(), concurrency=2))
            for _ in range(100):
                if len(started) == 2:
                    break
                await asyncio.sleep(0.01)
            self.assertEqual(len(started), 2)
            release.set()
            serving.cancel()
            await asyncio.gather(serving, return_exceptions=True)


class AvatarAndSecretTests(unittest.IsolatedAsyncioTestCase):
    async def test_avatar_accepts_only_real_images_with_fixed_type(self):
        import io as _io
        from PIL import Image
        from fastapi import UploadFile
        import importlib
        storage = importlib.import_module("app.services.minio_service")

        class FakeClient:
            def __init__(self):
                self.calls = []

            def put_object(self, **kwargs):
                self.calls.append(kwargs)

        service = storage.MinioService.__new__(storage.MinioService)
        service.client, service.avatar_bucket = FakeClient(), "avatars"
        with patch.object(storage.MinioService, "available", new=True),                 patch.object(settings, "MINIO_PUBLIC_BASE_URL", "/storage"):
            evil = UploadFile(file=_io.BytesIO(b"<script>alert(1)</script>"), filename="a.html")
            with self.assertRaises(ValueError):
                await service.upload_avatar("u1", evil)
            buffer = _io.BytesIO()
            Image.new("RGB", (4, 4), "red").save(buffer, format="PNG")
            disguised = UploadFile(file=_io.BytesIO(buffer.getvalue()), filename="a.html")
            url = await service.upload_avatar("u1", disguised)
        self.assertTrue(url.startswith("/storage/avatars/u1/") and url.endswith(".png"))
        self.assertEqual(service.client.calls[0]["content_type"], "image/png")

    async def test_avatar_with_oversized_dimensions_returns_400(self):
        import importlib
        import io as _io
        import struct
        import zlib
        from fastapi import HTTPException, UploadFile
        from app.routers import profile_router
        storage = importlib.import_module("app.services.minio_service")

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        # 文件只有几十字节，但声明了 30000x30000 像素
        header = struct.pack(">IIBBBBB", 30000, 30000, 8, 2, 0, 0, 0)
        bomb = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                + chunk(b"IDAT", zlib.compress(b"0")) + chunk(b"IEND", b""))
        upload = UploadFile(file=_io.BytesIO(bomb), filename="big.png")
        with patch.object(storage.MinioService, "available", new=True):
            with self.assertRaises(HTTPException) as caught:
                await profile_router.upload_avatar(file=upload, user=SimpleNamespace(id="u1"), db=None)
        self.assertEqual(caught.exception.status_code, 400)
        self.assertIn("尺寸过大", caught.exception.detail)

    def test_secret_file_created_once_across_racers(self):
        import tempfile
        from concurrent.futures import ThreadPoolExecutor
        from pathlib import Path
        from app.config import create_secret_file_once

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data" / ".secret"
            with ThreadPoolExecutor(8) as pool:
                values = set(pool.map(lambda i: create_secret_file_once(path, f"candidate-{i}"), range(8)))
            self.assertEqual(len(values), 1)
            self.assertEqual(path.read_text(encoding="utf-8"), values.pop())
