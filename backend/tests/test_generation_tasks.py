"""使用独立 PostgreSQL schema 验证任务 API、并发、产物提交与恢复，不调用模型。

在 backend 目录执行 venv/Scripts/python -m unittest discover -s tests -v。
"""
import asyncio
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import FastAPI
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.database import Base, get_db
from app.entity import GenerateRequest, GenerationManifest
from app.entity.db import DBChatSession, DBCoursewareResult, DBGenerationTask, DBOutputedFile, DBUser
from app.routers import courseware_router, generation_task_router
from app.services import artifacts, generation_tasks as tasks
from app.services.auth_service import create_access_token
from app.services.courseware_service import _register_generation_outputs


class GenerationTaskTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.schema = "mobao_tasks_test_" + uuid.uuid4().hex
        self.admin_engine = create_async_engine(settings.DATABASE_URL)
        async with self.admin_engine.begin() as connection:
            await connection.execute(text(f'CREATE SCHEMA "{self.schema}"'))
        self.engine = create_async_engine(
            settings.DATABASE_URL,
            connect_args={"server_settings": {"search_path": f"{self.schema},public"}},
        )
        async with self.engine.begin() as connection:
            # 强制在独立 schema 建表，避免检查 search_path 时复用 public 中的业务表。
            await connection.run_sync(lambda conn: Base.metadata.create_all(conn, checkfirst=False))
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.factory_patch = patch.object(tasks, "AsyncSessionLocal", self.factory)
        self.factory_patch.start()
        self.temp_dir = tempfile.TemporaryDirectory(prefix="mobao-tasks-test-")
        async with self.factory() as db:
            self.user = DBUser(username="teacher", hashed_password="unused")
            self.other_user = DBUser(username="other_teacher", hashed_password="unused")
            db.add_all([self.user, self.other_user])
            await db.flush()
            self.session = DBChatSession(
                user_id=self.user.id, title="测试备课",
                teaching_intent={"subject": "数学", "topic": "分数", "is_complete": True},
            )
            db.add(self.session)
            await db.commit()

        async def database():
            async with self.factory() as db:
                try:
                    yield db
                    await db.commit()
                except Exception:
                    await db.rollback()
                    raise

        app = FastAPI()
        app.include_router(generation_task_router.router)
        app.include_router(courseware_router.router)
        app.dependency_overrides[get_db] = database
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        self.headers = {"Authorization": "Bearer " + create_access_token(str(self.user.id), self.user.username)}
        self.payload = {"session_id": str(self.session.id), "generate_ppt": True, "generate_word": True}

    async def asyncTearDown(self):
        await self.client.aclose()
        self.factory_patch.stop()
        await self.engine.dispose()
        # schema 名只由固定前缀和 UUID 构成，清理范围限定在本次测试创建的 schema。
        async with self.admin_engine.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA "{self.schema}" CASCADE'))
        await self.admin_engine.dispose()
        self.temp_dir.cleanup()

    async def create_task(self, payload=None, request_id=None):
        headers = dict(self.headers)
        if request_id:
            headers["Idempotency-Key"] = str(request_id)
        response = await self.client.post("/api/courseware/tasks", json=payload or self.payload, headers=headers)
        self.assertEqual(response.status_code, 202, response.text)
        return response.json()

    async def detail(self, task_id):
        response = await self.client.get(f"/api/courseware/tasks/{task_id}", headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def manifest(self, kind):
        path = Path(self.temp_dir.name) / f"{uuid.uuid4().hex}.{kind}"
        path.write_text("generated file", encoding="utf-8")
        return GenerationManifest(primary=str(path), kind=kind)

    async def execute(self, generate):
        task = await tasks.claim_task(uuid.uuid4())
        self.assertIsNotNone(task)
        with patch.object(tasks, "_prepare_context", AsyncMock(return_value={})), patch.object(tasks, "_generate_output", generate):
            await tasks.run_task(task)
        return await self.detail(task.id)

    async def test_concurrent_submissions_share_one_active_task(self):
        first, second = await asyncio.gather(self.create_task(), self.create_task())
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["status"], "queued")
        self.assertEqual(list(first["steps"]), ["context", "ppt", "word"])
        async with self.factory() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(DBGenerationTask)), 1)
            self.assertEqual(await db.scalar(select(func.count()).select_from(DBCoursewareResult)), 1)
        # 新客户端从数据库恢复任务，不依赖原页面或本地存储。
        latest = await self.client.get("/api/courseware/tasks/latest", params={"session_id": self.session.id}, headers=self.headers)
        self.assertEqual(latest.json()["id"], first["id"])

    async def test_only_one_worker_can_claim_a_task(self):
        await self.create_task()
        claims = await asyncio.gather(tasks.claim_task(uuid.uuid4()), tasks.claim_task(uuid.uuid4()))
        self.assertEqual(sum(claim is not None for claim in claims), 1)

    async def test_idempotency_key_also_reuses_finished_task(self):
        request_id = uuid.uuid4()
        original = await self.create_task(request_id=request_id)
        result = await self.execute(AsyncMock(side_effect=lambda kind, *args: self.manifest(kind)))
        self.assertEqual(result["status"], "completed")
        repeated = await self.create_task(request_id=request_id)
        self.assertEqual(repeated["id"], original["id"])
        self.assertIsNone(await tasks.claim_task(uuid.uuid4()))

    async def test_partial_failure_retries_only_failed_output(self):
        original = await self.create_task()

        async def generate(kind, *args):
            if kind == "word":
                raise RuntimeError("模拟教案模型失败")
            return self.manifest(kind)

        result = await self.execute(AsyncMock(side_effect=generate))
        self.assertEqual(result["status"], "partial_success")
        self.assertEqual(set(result["failed"]), {"word"})
        self.assertEqual(result["steps"]["ppt"]["status"], "completed")
        retry = await self.client.post(f'/api/courseware/tasks/{original["id"]}/retry', headers=self.headers)
        repeated = await self.client.post(f'/api/courseware/tasks/{original["id"]}/retry', headers=self.headers)
        self.assertEqual(retry.status_code, 202)
        self.assertEqual(retry.json()["id"], repeated.json()["id"])
        generator = AsyncMock(side_effect=lambda kind, *args: self.manifest(kind))
        self.assertEqual((await self.execute(generator))["status"], "completed")
        self.assertEqual([call.args[0] for call in generator.await_args_list], ["word"])
        async with self.factory() as db:
            files = list((await db.scalars(select(DBOutputedFile))).all())
            self.assertEqual(sorted(file.kind for file in files), ["ppt", "word"])
            self.assertTrue(all(file.seq == 1 for file in files))

    async def test_context_failure_finishes_task_and_courseware(self):
        await self.create_task()
        task = await tasks.claim_task(uuid.uuid4())
        with patch.object(tasks, "_prepare_context", AsyncMock(side_effect=RuntimeError("资料准备失败"))):
            await tasks.run_task(task)
        result = await self.detail(task.id)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(set(result["failed"]), {"ppt", "word"})
        async with self.factory() as db:
            self.assertEqual((await db.get(DBCoursewareResult, task.courseware_id)).status, "failed")

    async def test_ppt_progress_is_persisted_during_generation(self):
        await self.create_task(dict(self.payload, generate_word=False))

        async def generate(kind, request, intent, context):
            await context["progress_callback"]("PPT Agent 第 3 轮 · 已编写 2 页")
            latest = await self.client.get(
                "/api/courseware/tasks/latest", params={"session_id": self.session.id}, headers=self.headers,
            )
            self.assertEqual(latest.json()["stage"], "PPT Agent 第 3 轮 · 已编写 2 页")
            self.assertEqual(latest.json()["steps"]["ppt"]["status"], "running")
            return self.manifest(kind)

        self.assertEqual((await self.execute(AsyncMock(side_effect=generate)))["status"], "completed")

    async def add_output(self, courseware_id, kind):
        original = self.manifest(kind)
        original.metadata = {"title": "原始课件"}
        if kind == "ppt":
            original.assets = {"script": [self.manifest("script").primary]}
        async with self.factory() as db:
            records = await _register_generation_outputs(
                db, original, user_id=self.user.id, session_id=self.session.id, courseware_id=courseware_id,
            )
            await db.commit()
        return records.primary

    async def submit_edit(self, **body):
        return await self.client.post("/api/courseware/tasks/edit", headers=self.headers, json={
            "session_id": str(self.session.id), "modification": "补充例题", **body,
        })

    async def test_edit_runs_in_queue_and_creates_child_version(self):
        await self.create_task()
        finished = await self.execute(AsyncMock(side_effect=lambda kind, *args: self.manifest(kind)))
        courseware_id = uuid.UUID(finished["courseware_id"])
        configs = {"default": {"model": "teacher-model", "api_key": "test-key"}}
        for kind, generator in [
            ("word", artifacts.word_generator_service), ("ppt", artifacts.editor_ppt_generator_service),
        ]:
            original = await self.add_output(courseware_id, kind)
            await self.add_output(courseware_id, kind)  # 更新的版本：修改仍须基于指定的旧版本
            with self.subTest(kind=kind), patch(
                "app.agents.services.llm_service.get_active_llm_configs_for_user", AsyncMock(return_value=configs),
            ), patch.object(generator, "generate_edit", AsyncMock(return_value=self.manifest(kind))) as generate:
                response = await self.submit_edit(target_kind=kind, target_file_id=str(original.id))
                self.assertEqual(response.status_code, 202, response.text)
                self.assertEqual((response.json()["status"], response.json()["is_edit"]), ("queued", True))
                generate.assert_not_called()
                await tasks.run_task(await tasks.claim_task(uuid.uuid4()))
                result = await self.detail(response.json()["id"])
                self.assertEqual(result["status"], "completed", result)
                self.assertEqual(generate.call_args.kwargs["llm_configs"], configs)
                async with self.factory() as db:
                    created = await db.get(DBOutputedFile, uuid.UUID(result["steps"][kind]["file_ids"][0]))
                    self.assertEqual((created.parent_file_id, created.user_prompt), (original.id, "补充例题"))
                    if kind == "ppt":
                        script = await db.scalar(select(DBOutputedFile).where(DBOutputedFile.primary_file_id == original.id))
                        self.assertEqual(generate.call_args.kwargs["original_js_path"], script.file_path)

    async def test_failed_edit_can_be_retried_and_keeps_courseware_usable(self):
        await self.create_task(dict(self.payload, generate_ppt=False))
        finished = await self.execute(AsyncMock(side_effect=lambda kind, *args: self.manifest(kind)))
        courseware_id = uuid.UUID(finished["courseware_id"])
        original = await self.add_output(courseware_id, "word")
        task = (await self.submit_edit(target_kind="word")).json()
        editor = AsyncMock(side_effect=RuntimeError("模拟模型失败"))
        with patch.object(artifacts.word_generator_service, "generate_edit", editor):
            await tasks.run_task(await tasks.claim_task(uuid.uuid4()))
        result = await self.detail(task["id"])
        self.assertEqual((result["status"], result["retryable"]), ("failed", True))
        async with self.factory() as db:
            self.assertEqual((await db.get(DBCoursewareResult, courseware_id)).status, "completed")
        retry = await self.client.post(f'/api/courseware/tasks/{task["id"]}/retry', headers=self.headers)
        self.assertTrue(retry.json()["is_edit"])
        editor = AsyncMock(return_value=self.manifest("word"))
        with patch.object(artifacts.word_generator_service, "generate_edit", editor):
            await tasks.run_task(await tasks.claim_task(uuid.uuid4()))
        result = await self.detail(retry.json()["id"])
        self.assertEqual(result["status"], "completed")
        async with self.factory() as db:
            created = await db.get(DBOutputedFile, uuid.UUID(result["steps"]["word"]["file_ids"][0]))
            self.assertEqual(created.parent_file_id, original.id)

    async def test_edit_validation_and_conflicts(self):
        self.assertEqual((await self.submit_edit(target_kind="word")).status_code, 404)
        self.assertEqual((await self.submit_edit(target_kind="game")).status_code, 400)
        self.assertEqual((await self.submit_edit(target_kind="word", modification="")).status_code, 422)
        generating = await self.create_task()
        await self.add_output(uuid.UUID(generating["courseware_id"]), "word")
        # 正在生成时修改意见必须被明确拒绝，不能返回那个生成任务冒充成功
        self.assertEqual((await self.submit_edit(target_kind="word")).status_code, 409)
        await self.execute(AsyncMock(side_effect=lambda kind, *args: self.manifest(kind)))
        await self.add_output(uuid.UUID(generating["courseware_id"]), "word")
        first, repeated = await self.submit_edit(target_kind="word"), await self.submit_edit(target_kind="word")
        self.assertEqual(first.json()["id"], repeated.json()["id"])
        self.assertEqual((await self.submit_edit(target_kind="word", modification="换一种改法")).status_code, 409)
        other = {"Authorization": "Bearer " + create_access_token(str(self.other_user.id), self.other_user.username)}
        response = await self.client.post("/api/courseware/tasks/edit", headers=other, json={
            "session_id": str(self.session.id), "target_kind": "word", "modification": "越权",
        })
        self.assertEqual(response.status_code, 404)

    async def test_interrupted_worker_resumes_after_completed_output(self):
        await self.create_task()
        task = await tasks.claim_task(uuid.uuid4())
        steps = {kind: dict(step) for kind, step in task.steps.items()}
        async with self.factory() as db:
            records = await _register_generation_outputs(
                db, self.manifest("ppt"), user_id=self.user.id,
                session_id=self.session.id, courseware_id=task.courseware_id,
            )
            steps["context"]["status"] = "completed"
            steps["ppt"].update(status="completed", file_ids=[str(records.primary.id)])
            steps["word"]["status"] = "running"
            await db.execute(update(DBGenerationTask).where(DBGenerationTask.id == task.id).values(
                steps=steps, heartbeat_at=tasks.utcnow() - timedelta(seconds=tasks.LEASE_SECONDS + 1),
            ))
            await db.commit()
        await tasks.recover_tasks()
        queued = await self.detail(task.id)
        self.assertEqual(queued["status"], "queued")
        self.assertEqual(queued["recovery_count"], 1)
        self.assertEqual(queued["steps"]["ppt"]["file_ids"], steps["ppt"]["file_ids"])
        with self.assertRaises(tasks.TaskOwnershipLost):
            await tasks.save_progress(task.id, task.worker_id, steps, "旧 Worker 提交")
        generator = AsyncMock(side_effect=lambda kind, *args: self.manifest(kind))
        self.assertEqual((await self.execute(generator))["status"], "completed")
        self.assertEqual([call.args[0] for call in generator.await_args_list], ["word"])
        async with self.factory() as db:
            self.assertEqual(await db.scalar(select(func.count()).select_from(DBOutputedFile)), 2)

    async def test_fresh_heartbeat_is_not_recovered(self):
        await self.create_task()
        task = await tasks.claim_task(uuid.uuid4())
        await tasks.recover_tasks()
        self.assertEqual((await self.detail(task.id))["status"], "running")

    async def test_timeout_marks_unfinished_outputs_failed(self):
        await self.create_task()
        task = await tasks.claim_task(uuid.uuid4())

        async def slow_context(*args):
            await asyncio.sleep(60)

        with patch.object(tasks, "_prepare_context", slow_context), patch.object(settings, "GENERATION_TASK_TIMEOUT", 0.02):
            await tasks.run_task(task)
        result = await self.detail(task.id)
        self.assertEqual(result["status"], "failed")
        self.assertIn("超时", result["error_message"])

    async def test_permissions_and_request_validation(self):
        task = await self.create_task()
        other_headers = {"Authorization": "Bearer " + create_access_token(str(self.other_user.id), self.other_user.username)}
        for method, path in [("GET", f'/api/courseware/tasks/{task["id"]}'), ("POST", f'/api/courseware/tasks/{task["id"]}/retry')]:
            response = await self.client.request(method, path, headers=other_headers)
            self.assertEqual(response.status_code, 404)
        payload = dict(self.payload, generate_ppt=False, generate_word=False, generate_game=False)
        response = await self.client.post("/api/courseware/tasks", json=payload, headers=self.headers)
        self.assertEqual(response.status_code, 422)
        response = await self.client.post("/api/courseware/tasks", json=dict(self.payload, session_id="invalid"), headers=self.headers)
        self.assertEqual(response.status_code, 422)

    async def test_legacy_endpoint_keeps_synchronous_response(self):
        async def process_next():
            while True:
                task = await tasks.claim_task(uuid.uuid4())
                if task:
                    await tasks.run_task(task)
                    return
                await asyncio.sleep(0.01)

        generator = AsyncMock(side_effect=lambda kind, *args: self.manifest(kind))
        with patch.object(tasks, "_prepare_context", AsyncMock(return_value={})), patch.object(tasks, "_generate_output", generator):
            response, _ = await asyncio.gather(
                self.client.post("/api/courseware/generate", json=self.payload, headers=self.headers), process_next(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "completed")
        self.assertEqual(len(response.json()["files"]), 2)

    async def test_separate_worker_process_persists_results(self):
        task = await self.create_task(dict(self.payload, generate_ppt=False))
        script = '''
import asyncio, sys, uuid
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.config import settings
from app.entity import GenerationManifest
from app.services import artifacts, generation_tasks as tasks
async def context(*args):
    return {}
async def generate(kind, *args):
    output = Path(sys.argv[2]) / 'separate-worker.docx'
    from docx import Document
    document = Document()
    document.add_heading('独立进程生成测试', 0)
    document.save(output)
    return GenerationManifest(primary=str(output), kind=kind)
async def main():
    engine = create_async_engine(settings.DATABASE_URL, connect_args={
        'server_settings': {'search_path': sys.argv[1] + ',public'}
    })
    tasks.AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    tasks._prepare_context = context
    tasks._generate_output = generate
    try:
        task = await tasks.claim_task(uuid.uuid4())
        assert task is not None
        await tasks.run_task(task)
    finally:
        await engine.dispose()
asyncio.run(main())
'''
        result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, "-X", "utf8", "-c", script, self.schema, self.temp_dir.name],
            cwd=str(Path(__file__).resolve().parents[1]), capture_output=True, text=True,
            encoding="utf-8", timeout=120,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        restored = await self.detail(task["id"])
        self.assertEqual(restored["status"], "completed")
        self.assertTrue(restored["steps"]["word"]["file_ids"])


if __name__ == "__main__":
    unittest.main()
