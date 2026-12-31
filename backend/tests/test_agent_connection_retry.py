import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from openai import APIConnectionError

from app.agents.services import agent_ppt_generator as module


class AgentConnectionRetryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.agent = module._DeckAgent.__new__(module._DeckAgent)
        self.create = AsyncMock()
        self.agent.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=self.create)))
        self.agent.model, self.agent.messages, self.agent.tools, self.agent.max_tokens = "m", [], [], 100
        self.error = APIConnectionError(request=httpx.Request("POST", "http://model.invalid"))

    async def test_short_outage_is_retried(self):
        self.create.side_effect = [self.error, self.error, "ok"]
        with patch.object(module, "CONNECTION_RETRY_DELAYS", (0, 0)):
            self.assertEqual(await self.agent._complete(timeout=10), "ok")
        self.assertEqual(self.create.await_count, 3)

    async def test_long_outage_still_fails(self):
        self.create.side_effect = self.error
        with patch.object(module, "CONNECTION_RETRY_DELAYS", (0, 0)), self.assertRaises(APIConnectionError):
            await self.agent._complete(timeout=10)
        self.assertEqual(self.create.await_count, 3)

    async def test_retry_does_not_exceed_deadline(self):
        self.create.side_effect = self.error
        started = time.monotonic()
        with patch.object(module, "CONNECTION_RETRY_DELAYS", (60,)), self.assertRaises(APIConnectionError):
            await self.agent._complete(timeout=1)
        self.assertLess(time.monotonic() - started, 1)


if __name__ == "__main__":
    unittest.main()
