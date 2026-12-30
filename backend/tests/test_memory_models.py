"""记忆功能的模型调用必须使用用户自己的配置，未配置时才用服务器默认模型。"""
import unittest
from unittest.mock import AsyncMock, Mock, patch

from app.agents.memory.memory_manager import MemoryManager
from app.agents.services import llm_service as llm_module, memory_service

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
        manager.short_term = Mock(add_message=AsyncMock(return_value=(5, [{'role': 'user', 'content': 'old'}])))
        manager.summary = Mock(get_combined_summary=AsyncMock(return_value='previous'))
        manager.create_summary_from_old_messages = AsyncMock()
        manager._refresh_memory_ttls = AsyncMock()
        with patch.object(memory_service, 'get_memory_manager', AsyncMock(return_value=manager)):
            await memory_service.add_message_to_memory('session', 'user', 'new', llm_configs=CONFIGS)
        self.assertEqual(manager.create_summary_from_old_messages.call_args.kwargs['summary_text'], 'user summary')
        self.assertIn('previous', self.user_llm.chat.call_args.args[0][1]['content'])
        self.server_llm.chat.assert_not_awaited()
