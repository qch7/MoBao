"""对话选择、生成快照与失败重试的资料范围回归。"""
import unittest
import uuid
from unittest.mock import AsyncMock, patch

from sqlalchemy import select, update

import test_generation_tasks
from app.entity import ChatRequest, TeachingIntent
from app.entity.db import DBChatSession, DBGenerationTask, DBPersonalLibrary
from app.routers import graph_chat_router
from app.services import courseware_service, generation_tasks as tasks
from app.services.knowledge_selection import save_knowledge_selection
from app.config import settings


class KnowledgeSelectionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests('test_concurrent_submissions_share_one_active_task')
        await self.case.asyncSetUp()
        self.case.client._transport.app.include_router(graph_chat_router.router)

    async def asyncTearDown(self):
        await self.case.asyncTearDown()

    async def test_context_uses_selected_source_and_skips_disabled_library(self):
        async with self.case.factory() as db:
            session = await db.get(DBChatSession, self.case.session.id)
            library = DBPersonalLibrary(user_id=self.case.user.id, name='synthetic')
            db.add(library)
            await db.flush()
            await save_knowledge_selection(db, session,
                ChatRequest(message='synthetic', knowledge_source='personal', library_id=library.id), self.case.user.id)
            with patch.object(courseware_service.rag_service, 'get_augmented_context', AsyncMock(return_value='selected')) as retrieve, \
                 patch.object(courseware_service, 'get_memory_context', AsyncMock(return_value={})): 
                _, context = await courseware_service._collect_context(db, session, TeachingIntent())
                self.assertEqual(context, 'selected')
                self.assertEqual(retrieve.call_args.kwargs['user_id'], str(self.case.user.id))
                self.assertEqual(retrieve.call_args.kwargs['library_id'], str(library.id))
                self.assertEqual(retrieve.call_args.kwargs['knowledge_source'], 'personal')
                retrieve.reset_mock()
                session.knowledge_source = 'none'
                await courseware_service._collect_context(db, session, TeachingIntent())
                retrieve.assert_not_awaited()

    async def test_queued_and_retried_tasks_keep_original_selection(self):
        library_id = uuid.uuid4()
        async with self.case.factory() as db:
            await db.execute(update(DBChatSession).values(knowledge_source='personal', library_id=library_id))
            await db.commit()
        created = await self.case.create_task()
        task = await tasks.claim_task(uuid.uuid4())
        async with self.case.factory() as db:
            await db.execute(update(DBChatSession).values(knowledge_source='none', library_id=None))
            await db.commit()
        expected = {'knowledge_source': 'personal', 'library_id': str(library_id)}
        with patch.object(tasks, '_collect_context', AsyncMock(return_value=('', ''))) as collect:
            await tasks._prepare_context(task, TeachingIntent())
            self.assertEqual(collect.call_args.kwargs['knowledge_selection'], expected)
        await tasks.fail_task(task.id, task.worker_id, 'synthetic failure')
        response = await self.case.client.post(f'/api/courseware/tasks/{task.id}/retry', headers=self.case.headers)
        self.assertEqual(response.status_code, 202, response.text)
        async with self.case.factory() as db:
            retried = await db.get(DBGenerationTask, uuid.UUID(response.json()['id']))
            self.assertEqual(retried.request_json['knowledge_snapshot'], expected)

    async def test_invalid_source_and_foreign_library_are_rejected(self):
        async with self.case.factory() as db:
            library = DBPersonalLibrary(user_id=self.case.other_user.id, name='synthetic private')
            db.add(library)
            await db.commit()
        with patch.object(settings, 'ENABLE_STREAMING', True):
            invalid = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers,
                json={'message': 'synthetic', 'knowledge_source': 'unexpected'})
            foreign = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers,
                json={'message': 'synthetic', 'knowledge_source': 'personal', 'library_id': str(library.id)})
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(foreign.status_code, 404)
