"""记忆功能的模型调用必须使用用户自己的配置，未配置时才用服务器默认模型。"""
import unittest
from unittest.mock import AsyncMock, Mock, patch

from app.agents.memory.memory_manager import MemoryManager
from app.agents.memory.short_term_memory import ShortTermMemory
from app.agents.services import llm_service as llm_module, memory_service
from app.config import settings

CONFIGS = {'default': {'api_key': 'user-key', 'base_url': 'https://user.example/v1', 'model': 'user-model', 'provider': 'x'}}


class MemoryModelTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.user_llm = Mock(client=Mock(close=AsyncMock()))
        self.server_llm = Mock()
        for llm, label in ((self.user_llm, 'user'), (self.server_llm, 'server')):
            llm.extract_json = AsyncMock(return_value={'should_store': False})
            llm.chat = AsyncMock(return_value=f'{label} summary')
        self.factory = Mock(return_value=self.user_llm)
        for item in (patch.object(llm_module, 'LLMService', self.factory),
                     patch.object(llm_module, 'llm_service', self.server_llm)):
            item.start()
            self.addCleanup(item.stop)

    async def call_all(self, configs):
        await memory_service.extract_active_memory_items('synthetic', llm_configs=configs)
        await memory_service.extract_long_term_profile_update('synthetic', llm_configs=configs)
        await memory_service.extract_long_term_rag_memory('synthetic', 'reply', llm_configs=configs)

    async def test_user_model_is_used_and_closed(self):
        await self.call_all(CONFIGS)
        self.assertEqual(self.user_llm.extract_json.await_count, 3)
        self.server_llm.extract_json.assert_not_awaited()
        self.assertEqual(self.factory.call_args.kwargs['api_key'], 'user-key')
        self.assertEqual(self.user_llm.client.close.await_count, 3)

    async def test_server_model_is_the_fallback(self):
        await self.call_all({})
        self.assertEqual(self.server_llm.extract_json.await_count, 3)
        self.factory.assert_not_called()

    async def test_window_overflow_summary_uses_user_model(self):
        manager = MemoryManager(Mock())
        manager.short_term = Mock(
            get_message_count=AsyncMock(return_value=settings.MEMORY_WINDOW_SIZE + 1),
            get_messages_for_summary=AsyncMock(return_value=[{'role': 'user', 'content': 'old'}]),
            drop_oldest=AsyncMock(),
        )
        manager.summary = Mock(get_combined_summary=AsyncMock(return_value='previous'))
        manager.create_summary_from_old_messages = AsyncMock()
        with patch.object(memory_service, 'get_memory_manager', AsyncMock(return_value=manager)):
            await memory_service.check_and_summarize('session', llm_configs=CONFIGS)
        self.assertEqual(manager.create_summary_from_old_messages.call_args.kwargs['summary_text'], 'user summary')
        self.assertIn('previous', self.user_llm.chat.call_args.args[0][1]['content'])
        self.server_llm.chat.assert_not_awaited()
        manager.short_term.drop_oldest.assert_awaited_once_with('session', 1)


class ShortTermMemoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_message_arriving_during_summary_is_not_lost(self):
        """用最小的列表实现模拟 Redis，验证压缩期间到达的消息既不丢失也不重复。"""
        store = []

        class FakeRedis:
            async def lpush(self, key, value): store.insert(0, value)
            async def llen(self, key): return len(store)
            async def expire(self, *args): return True
            async def exists(self, key): return bool(store)
            async def lrange(self, key, start, end): return store[start:None if end == -1 else end + 1]
            async def ltrim(self, key, start, end): store[:] = store[start:len(store) + end + 1 if end < 0 else end + 1]

        memory = ShortTermMemory(FakeRedis())
        window = memory.window_size
        for index in range(window + 2):
            await memory.add_message('s', 'user', str(index))
        overflow = await memory.get_messages_for_summary('s', 2)
        self.assertEqual([m['content'] for m in overflow], ['0', '1'])
        self.assertEqual(len(await memory.get_messages('s')), window + 2)  # 压缩前上下文仍能看到
        await memory.add_message('s', 'user', 'new')
        await memory.drop_oldest('s', len(overflow))
        self.assertEqual([m['content'] for m in await memory.get_messages('s')],
                         [str(i) for i in range(2, window + 2)] + ['new'])
