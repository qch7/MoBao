"""短暂失联重试、租约回收和真实子进程退出回归。"""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import test_generation_tasks
from app.agents.services.node_sandbox import run_generated_script
from app.services import generation_tasks as tasks
from app.services.managed_process import run_process


class ProcessTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancellation_terminates_child_tree(self):
        with tempfile.TemporaryDirectory(prefix='mobao-process-test-') as directory:
            root = Path(directory)
            ready = root / 'ready'
            late = root / 'late'
            child = "import time; from pathlib import Path; time.sleep(1); Path('late').write_text('unexpected')"
            script = 'import subprocess, sys, time; from pathlib import Path; subprocess.Popen([sys.executable,"-c",' + repr(child) + ']); Path("ready").touch(); time.sleep(10)'
            task = asyncio.create_task(run_process([sys.executable, '-c', script], cwd=root, env=os.environ.copy(), timeout=20))
            try:
                async with asyncio.timeout(10):
                    while not ready.exists():
                        await asyncio.sleep(0.02)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                await asyncio.sleep(1.2)
                self.assertFalse(late.exists())
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_timeout_preserves_output_and_stops_process(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(subprocess.TimeoutExpired) as raised:
                await run_process([sys.executable, '-u', '-c', 'import time; print("ready"); time.sleep(10)'],
                    cwd=directory, env=os.environ.copy(), timeout=0.4)
            self.assertIn('ready', raised.exception.output)

    @unittest.skipUnless(shutil.which('node'), 'Node unavailable')
    async def test_node_sandbox_cancellation_stops_script(self):
        with tempfile.TemporaryDirectory(prefix='mobao-node-test-') as directory:
            root = Path(directory)
            script = root / 'cancel.js'
            script.write_text("const fs = require('fs'); fs.writeFileSync('ready',''); setTimeout(()=>fs.writeFileSync('late','unexpected'),1000);", encoding='utf-8')
            task = asyncio.create_task(run_generated_script(script, root, root, timeout=10))
            try:
                async with asyncio.timeout(10):
                    while not (root / 'ready').exists():
                        if task.done():
                            await task
                        await asyncio.sleep(0.02)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                await asyncio.sleep(1.2)
                self.assertFalse((root / 'late').exists())
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


class TaskResilienceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests('test_concurrent_submissions_share_one_active_task')
        await self.case.asyncSetUp()

    async def asyncTearDown(self):
        await self.case.asyncTearDown()

    async def test_transient_heartbeat_error_retries_without_cancelling_generation(self):
        await self.case.create_task()
        task = await tasks.claim_task(uuid.uuid4())
        calls = 0
        resumed = asyncio.Event()
        factory = self.case.factory

        def intermittent_factory():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError('synthetic temporary disconnect')
            resumed.set()
            return factory()

        with patch.object(tasks, 'AsyncSessionLocal', intermittent_factory), patch.object(tasks, 'HEARTBEAT_SECONDS', 0.01):
            heartbeat = asyncio.create_task(tasks._heartbeat(task.id, task.worker_id))
            await asyncio.wait_for(resumed.wait(), timeout=5)
            await asyncio.sleep(0.05)
            self.assertFalse(heartbeat.done())
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)
        self.assertEqual((await self.case.detail(task.id))['status'], 'running')

    async def test_lease_expiry_requeues_only_owned_task_after_execution_cleanup(self):
        await self.case.create_task()
        task = await tasks.claim_task(uuid.uuid4())
        cleaned = False

        async def execution(_):
            nonlocal cleaned
            try:
                await asyncio.sleep(60)
            finally:
                cleaned = True

        async def expired(*args):
            await asyncio.sleep(0.02)
            raise tasks.TaskLeaseExpired('synthetic lease expiry')

        with patch.object(tasks, '_execute_task', execution), patch.object(tasks, '_heartbeat', expired):
            await tasks.run_task(task)
        self.assertTrue(cleaned)
        result = await self.case.detail(task.id)
        self.assertEqual(result['status'], 'queued')
        self.assertEqual(result['recovery_count'], 1)

    async def test_heartbeat_has_bounded_lease_on_repeated_failure(self):
        with patch.object(tasks, 'AsyncSessionLocal', side_effect=OSError('synthetic disconnect')), \
             patch.object(tasks, 'HEARTBEAT_SECONDS', 0.01), patch.object(tasks, 'LEASE_SECONDS', 0.03):
            with self.assertRaises(tasks.TaskLeaseExpired):
                await asyncio.wait_for(tasks._heartbeat(uuid.uuid4(), uuid.uuid4()), timeout=1)
