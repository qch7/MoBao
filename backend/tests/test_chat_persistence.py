"""流式对话的提交、断线与历史表升级回归。"""
import asyncio
import json
import unittest
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

from sqlalchemy import select

import test_generation_tasks
from app.agents.services import graph_dialog_service as service, memory_service
from app.config import settings
from app.entity import ChatRequest
from app.entity.db import DBChatMessage, DBChatSession
from app.routers import graph_chat_router
from app.services.background_jobs import BackgroundJobs, background_jobs


class ChatPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.case = test_generation_tasks.GenerationTaskTests('test_concurrent_submissions_share_one_active_task')
        await self.case.asyncSetUp()
        self.case.client._transport.app.include_router(graph_chat_router.router)
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(service, 'AsyncSessionLocal', self.case.factory))
        for name in ('ensure_session_exists', 'add_message_to_memory', 'check_and_summarize',
                     'bind_profile_to_session', 'get_bound_profile', 'extract_long_term_rag_memory',
                     'silently_extract_active_memories', 'silently_update_long_term_profile', 'get_memory_context', 'remember_user_explicit_memory'):
            self.stack.enter_context(patch.object(memory_service, name, AsyncMock(return_value={})))
        self.stack.enter_context(patch.object(memory_service, 'list_active_memories', AsyncMock(return_value=[])))
        self.stack.enter_context(patch.object(memory_service, 'get_bound_profile', AsyncMock(return_value=None)))
        self.stack.enter_context(patch.object(service, 'get_active_llm_configs_for_user', AsyncMock(return_value={})))
        for name in ('get_session_augmented_context', 'get_cross_session_augmented_context', 'add_session_turn'):
            self.stack.enter_context(patch.object(service.rag_service, name, AsyncMock(return_value='')))

    async def asyncTearDown(self):
        await background_jobs.drain(timeout=5)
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

    async def test_streaming_updates_profile_and_passes_user_model_to_memory(self):
        configs = {'default': {'api_key': 'user-key', 'base_url': 'https://user.example/v1', 'model': 'user-model'}}
        with patch.object(service, 'get_graph', return_value=self.graph()), \
                patch.object(service, 'get_active_llm_configs_for_user', AsyncMock(return_value=configs)):
            events = [event async for event in service.stream_graph_chat(self.request(), self.case.user.id)]
            await background_jobs.drain(timeout=5)
        self.assertIn('final', events[-1])
        user_id = str(self.case.user.id)
        self.assertEqual(memory_service.silently_update_long_term_profile.call_args.kwargs['user_id'], user_id)
        self.assertEqual(memory_service.get_memory_context.call_args.kwargs['user_id'], user_id)
        for name in ('silently_update_long_term_profile', 'silently_extract_active_memories',
                     'extract_long_term_rag_memory', 'check_and_summarize'):
            for call in getattr(memory_service, name).call_args_list:
                self.assertEqual(call.kwargs['llm_configs'], configs, name)
            getattr(memory_service, name).assert_awaited()

    async def test_non_streaming_runs_the_same_turn(self):
        with patch.object(settings, 'ENABLE_STREAMING', False), patch.object(service, 'get_graph', return_value=self.graph()):
            response = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers,
                json={'session_id': str(self.case.session.id), 'message': 'synthetic', 'knowledge_source': 'none'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['message'], 'saved reply')
        await background_jobs.drain(timeout=5)
        memory_service.silently_update_long_term_profile.assert_awaited_once()
        self.assertEqual([row.status for row in await self.messages()], ['completed', 'completed'])

    async def test_non_streaming_failure_returns_500_and_keeps_partial_reply(self):
        with patch.object(settings, 'ENABLE_STREAMING', False), \
                patch.object(service, 'get_graph', return_value=self.graph(fail=True)):
            response = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers,
                json={'session_id': str(self.case.session.id), 'message': 'synthetic', 'knowledge_source': 'none'})
        self.assertEqual(response.status_code, 500)
        self.assertEqual((await self.messages())[1].status, 'failed')

    async def test_slow_memory_work_does_not_delay_the_reply(self):
        release = asyncio.Event()
        finished = []

        async def slow(*args, **kwargs):
            await release.wait()
            finished.append(True)
            return {}

        async def consume():
            return [event async for event in service.stream_graph_chat(self.request(), self.case.user.id)]

        with patch.object(service, 'get_graph', return_value=self.graph()), \
                patch.object(memory_service, 'silently_extract_active_memories', slow), \
                patch.object(memory_service, 'check_and_summarize', slow):
            events = await asyncio.wait_for(consume(), timeout=10)
            self.assertIn('final', events[-1])
            self.assertEqual(finished, [])
            release.set()
            await background_jobs.drain(timeout=5)
        self.assertEqual(len(finished), 2)
        service.rag_service.add_session_turn.assert_awaited_once()
        self.assertEqual(service.rag_service.add_session_turn.call_args.kwargs['turn_index'], 1)

    async def test_memory_failure_does_not_break_the_reply(self):
        with patch.object(service, 'get_graph', return_value=self.graph()), \
                patch.object(memory_service, 'silently_update_long_term_profile', AsyncMock(side_effect=RuntimeError('synthetic'))), \
                patch.object(memory_service, 'get_memory_context', AsyncMock(side_effect=ConnectionError('synthetic'))), \
                patch.object(service.rag_service, 'add_session_turn', AsyncMock(side_effect=RuntimeError('synthetic'))):
            events = [event async for event in service.stream_graph_chat(self.request(), self.case.user.id)]
        self.assertIn('final', events[-1])
        self.assertEqual((await self.messages())[1].status, 'completed')

    async def test_daily_message_quota(self):
        with patch.object(settings, 'CHAT_DAILY_LIMIT_PER_USER', 1), patch.object(service, 'get_graph', return_value=self.graph()):
            body = {'session_id': str(self.case.session.id), 'message': 'synthetic', 'knowledge_source': 'none'}
            first = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers, json=body)
            second = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers, json=body)
        self.assertEqual((first.status_code, second.status_code), (200, 429))
        self.assertEqual(len(await self.messages()), 2)

    async def test_foreign_session_is_rejected_before_streaming(self):
        async with self.case.factory() as db:
            session = DBChatSession(user_id=self.case.other_user.id)
            db.add(session)
            await db.commit()
        with patch.object(settings, 'ENABLE_STREAMING', True):
            response = await self.case.client.post('/api/agent/chat/send', headers=self.case.headers,
                json={'session_id': str(session.id), 'message': 'synthetic'})
        self.assertEqual(response.status_code, 404)


class BackgroundJobTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_key_runs_in_order_and_failures_do_not_block(self):
        jobs, log, gate = BackgroundJobs(), [], asyncio.Event()

        async def first():
            await gate.wait()
            log.append('first')
            raise RuntimeError('synthetic')

        async def record(name):
            log.append(name)

        jobs.submit('a', first)
        jobs.submit('a', lambda: record('second'))
        await jobs.submit('b', lambda: record('other'))
        self.assertEqual(log, ['other'])
        gate.set()
        await jobs.drain(timeout=5)
        self.assertEqual(log, ['other', 'first', 'second'])

    async def test_drain_cancels_jobs_after_timeout(self):
        jobs = BackgroundJobs()
        task = jobs.submit('a', asyncio.Event().wait)
        await jobs.drain(timeout=0.01)
        self.assertTrue(task.cancelled())


class ReplyExtractorTests(unittest.TestCase):
    def test_split_escapes_and_latex_are_streamed_once(self):
        reply = '设 $\\frac{1}{2}$\n"引号" 😀 完'
        raw = json.dumps({'reply_to_user': reply, 'updated_intent': {'topic': '分数'}})
        extractor = service._ReplyExtractor()
        self.assertEqual(''.join(extractor.feed('run', char) for char in raw), reply)
        self.assertEqual(extractor.feed('other', raw), reply)
