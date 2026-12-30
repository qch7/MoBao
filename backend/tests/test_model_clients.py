"""模型客户端：互相独立、共用证书、未显式关闭时也会释放连接。"""
import asyncio
import gc
import unittest
from unittest.mock import patch

from app.agents.core.llm_factory import create_agent_llm
from app.agents.core.openai_client import SharedCertAsyncClient, create_openai_client, shared_ssl_context


class ModelClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_clients_are_isolated_without_reloading_certificates(self):
        shared_ssl_context()
        with patch('ssl.create_default_context', side_effect=AssertionError('重复加载证书')):
            first = create_openai_client('key-a', 'https://a.invalid/v1')
            second = create_openai_client('key-b', 'https://b.invalid/v1', timeout=300)
            llm = create_agent_llm({'llm_configs': {'default': {
                'api_key': 'key-c', 'base_url': 'https://c.invalid/v1', 'model': 'm'}}}, 'supervisor')
        self.assertIsNot(first._client, second._client)
        self.assertEqual((first.api_key, second.api_key, second.timeout), ('key-a', 'key-b', 300))
        self.assertEqual(str(llm.root_async_client.base_url), 'https://c.invalid/v1/')
        await first.close()
        self.assertFalse(second.is_closed())
        await second.close()

    async def test_abandoned_client_is_closed_on_collection(self):
        closed = asyncio.Event()

        async def aclose(_self):
            closed.set()

        with patch.object(SharedCertAsyncClient, 'aclose', aclose):
            client = create_openai_client('key', 'https://a.invalid/v1')
            del client
            gc.collect()
            await asyncio.wait_for(closed.wait(), 1)


if __name__ == '__main__':
    unittest.main()
