"""SKILL.md 驱动的技能必须全部注册并暴露给 Interviewer；视频技能拒绝危险链接。"""
import unittest
from unittest.mock import AsyncMock, patch

from app.agents.agents.ChatAgent.tool.interviewer_tools import _build_interviewer_tools
from app.agents.skills import skill_registry
from app.agents.skills.video_summarizer_baidu import handler as video_handler

EXPECTED_SKILLS = {"pdf_summarizer", "word_summarizer", "text_summarizer", "video_summarizer"}


class SkillRegistrationTests(unittest.TestCase):
    def test_all_skills_registered(self):
        self.assertEqual({skill.name for skill in skill_registry.list_all()}, EXPECTED_SKILLS)

    def test_skills_exposed_to_interviewer(self):
        tools = _build_interviewer_tools("00000000-0000-0000-0000-000000000000", [], {}, None)
        self.assertTrue(EXPECTED_SKILLS <= {tool.name for tool in tools})


class VideoUrlValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_option_injection_and_internal_targets(self):
        for url in ("--exec=calc", "file:///etc/passwd", "http://127.0.0.1:9000/", "http://169.254.169.254/",
                    "http://[::1]/", "http://user:pw@example.com/v"):
            with self.subTest(url=url):
                self.assertIsNotNone(await video_handler._validate_video_url(url))

    async def test_rejected_url_never_reaches_yt_dlp(self):
        skill = skill_registry.get("video_summarizer")
        with patch.object(video_handler.settings, "BAIDU_SPEECH_API_KEY", "key"), \
                patch.object(video_handler.settings, "BAIDU_SPEECH_SECRET_KEY", "secret"), \
                patch.object(video_handler, "_run", AsyncMock()) as run:
            result = await skill.execute({}, video_url="--exec=calc")
        self.assertEqual(result["error"], "invalid_video_url")
        run.assert_not_awaited()
