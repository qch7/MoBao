import unittest
from unittest.mock import AsyncMock

from app.agents.services.game_generator import extract_html
from app.agents.services.llm_service import LLMService
from app.config import settings

PAGE = "<!DOCTYPE html>\n<html><body>题目</body></html>"


class ExtractHtmlTests(unittest.TestCase):
    def test_surrounding_text_and_fences_are_removed(self):
        for raw in (PAGE, f"```html\n{PAGE}\n```", f"这是一个小游戏。\n```html\n{PAGE}\n```\n---\n**优化建议：** 修改 `questions`。"):
            self.assertEqual(extract_html(raw), PAGE)

    def test_missing_doctype_and_truncated_output(self):
        self.assertEqual(extract_html("<html><body></body></html>"), "<!DOCTYPE html>\n<html><body></body></html>")
        self.assertEqual(extract_html("```html\n<!DOCTYPE html>\n<html><body>题\n```"), "<!DOCTYPE html>\n<html><body>题\n</html>")


class UntruncatedChatTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = LLMService.__new__(LLMService)

    async def test_truncated_output_is_retried_with_more_tokens(self):
        self.service._complete = AsyncMock(side_effect=[("半截", "length"), (PAGE, "stop")])
        self.assertEqual(await self.service.chat_untruncated([], max_tokens=16384), PAGE)
        self.assertEqual([call.args[2] for call in self.service._complete.call_args_list], [16384, 32768])

    async def test_output_still_truncated_at_cap_fails(self):
        self.service._complete = AsyncMock(return_value=("半截", "length"))
        with self.assertRaises(ValueError):
            await self.service.chat_untruncated([], max_tokens=settings.LLM_MAX_TOKENS_RETRY_CAP)


if __name__ == "__main__":
    unittest.main()
