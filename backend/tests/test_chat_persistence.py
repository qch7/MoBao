"""流式对话的提交、断线与历史表升级回归。"""
import json
import unittest
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

from sqlalchemy import select, text

import test_generation_tasks
from app.agents.services import graph_dialog_service as service, memory_service
from app.config import settings
from app.entity import ChatRequest
from app.entity.db import DBChatMessage, DBChatSession
from app.routers import graph_chat_router
from app.services.schema_migrations import apply_migrations, MIGRATIONS


class ChatPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests('test_concurrent_submissions_share_one_active_task')
        await self.case.asyncSetUp()
        self.case.client._transport.app.include_router(graph_chat_router.router)
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(service, 'AsyncSessionLocal', self.case.factory))
        for name in ('ensure_session_exists', 'add_message_to_memory', 'check_and_summarize',
                     'bind_profile_to_session', 'get_bound_profile', 'extract_long_term_rag_memory',
                     'silently_extract_active_memories', 'get_memory_context', 'remember_user_explicit_memory'):
            self.stack.enter_context(patch.object(memory_service, name, AsyncMock(return_value={})))
        self.stack.enter_context(patch.object(memory_service, 'list_active_memories', AsyncMock(return_value=[])))
        self.stack.enter_context(patch.object(memory_service, 'get_bound_profile', AsyncMock(return_value=None)))
        self.stack.enter_context(patch.object(service, 'get_active_llm_configs_for_user', AsyncMock(return_value={})))
        for name in ('get_session_augmented_context', 'get_cross_session_augmented_context', 'add_session_turn'):
            self.stack.enter_context(patch.object(service.rag_service, name, AsyncMock(return_value='')))

    async def asyncTearDown(self):
        self.stack.close()
        await self.case.asyncTearDown()

    def request(self):
        return ChatRequest(session_id=str(self.case.session.id), message='synthetic question', knowledge_source='none')

    def graph(self, fail=False):
        class Graph:
            async def astream_events(inner, state, **kwargs):
                yield {'event': 'on_custom_event', 'name': 'interviewer_content', 'run_id': 'synthetic',
                       'data': {'content': '{"reply_to_user":"saved reply"}'}}
                if fail:
                    raise RuntimeError('synthetic failure')
                yield {'event': 'on_chain_end', 'name': 'LangGraph', 'parent_ids': [], 'run_id': 'synthetic',
                       'data': {'output': {**state, 'messages': [{'content': 'saved reply'}]}}}
        return Graph()

    async def messages(self):
        async with self.case.factory() as db:
            return list((await db.scalars(select(DBChatMessage).order_by(DBChatMessage.created_at))).all())

    async def test_disconnect_keeps_prompt_and_partial_reply(self):
        with patch.object(service, 'get_graph', return_value=self.graph()):
            stream = service.stream_graph_chat(self.request(), self.case.user.id)
            accepted = json.loads((await anext(stream))[6:])
            self.assertEqual(accepted['type'], 'session')
            self.assertEqual(len(await self.messages()), 1)
            self.assertIn('saved reply', await anext(stream))
            await stream.aclose()
        rows = await self.messages()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1].content, 'saved reply')
        self.assertEqual(rows[1].status, 'interrupted')
        self.assertEqual(rows[1].reply_to_id, rows[0].id)
        response = await self.case.client.get(f'/api/agent/chat/sessions/{self.case.session.id}', headers=self.case.headers)
        self.assertEqual(response.json()['messages'][1]['status'], 'interrupted')

    async def test_completed_reply_is_saved_once(self):
        with patch.object(service, 'get_graph', return_value=self.graph()):
            events = [event async for event in service.stream_graph_chat(self.request(), self.case.user.id)]
        self.assertIn('final', events[-1])
        rows = await self.messages()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1].status, 'completed')

    async def test_model_failure_preserves_partial_reply(self):
        with patch.object(service, 'get_graph', return_value=self.graph(fail=True)):
            events = [event async for event in service.stream_graph_chat(self.request(), self.case.user.id)]
        self.assertIn('error', events[-1])
        rows = await self.messages()
        self.assertEqual(rows[1].status, 'failed')
        self.assertEqual(rows[1].content, 'saved reply')

    async def test_memory_command_creates_one_turn_and_one_session(self):
        with patch.object(service, 'get_graph') as graph:
            events = [event async for event in service.stream_graph_chat(
                ChatRequest(message='记住我喜欢简洁的课程', knowledge_source='none'), self.case.user.id)]
            graph.assert_not_called()
        self.assertIn('final', events[-1])
        self.assertEqual(len(await self.messages()), 2)
        async with self.case.factory() as db:
            sessions = (await db.scalars(select(DBChatSession))).all()
            self.assertEqual(len(sessions), 2)

    async def test_foreign_session_is_rejected_before_streaming(self):
        async with self.case.factory() as db:
            session = DBChatSession(user_id=self.case.other_user.id)
            db.add(session)
            await db.commit()
        with patch.object(settings, 'ENABLE_STREAMING', True):
            response = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers,
                json={'session_id': str(session.id), 'message': 'synthetic'})
        self.assertEqual(response.status_code, 404)

    async def test_legacy_schema_migration_is_idempotent(self):
        async with self.case.engine.begin() as connection:
            self.assertEqual(await connection.scalar(text('SELECT current_schema()')), self.case.schema)
            await connection.execute(text('ALTER TABLE chat_messages DROP COLUMN status, DROP COLUMN reply_to_id CASCADE'))
            await apply_migrations(connection)
            await apply_migrations(connection)
            self.assertEqual(await connection.scalar(text('SELECT COUNT(*) FROM mobao_schema_migrations')), len(MIGRATIONS))
        async with self.case.factory() as db:
            db.add(DBChatMessage(session_id=self.case.session.id, role='user', content='legacy compatible'))
            await db.commit()
