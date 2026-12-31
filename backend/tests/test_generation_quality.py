"""模型配置传递和 PPT 内容复审的回归测试，模型与 Node 构建使用模拟实现。"""
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from app.config import settings
from app.entity import GenerateRequest, GenerationManifest, TeachingIntent
from app.agents.agents.ReviewerAgent import reviewer
from app.agents.agents.ReviewerAgent.reviewer import ReviewResult
from app.agents.services import agent_ppt_generator as agent_module
from app.agents.services import llm_service as llm_module
from app.agents.services.game_generator import game_generator_service
from app.agents.services.ppt_generator import ppt_generator_service
from app.agents.services.word_generator import word_generator_service
from app.agents.services.ppt_engines import generate_ppt
from app.services import generation_tasks


CONFIGS = {
    "default": {"api_key": "test-default-key", "base_url": "http://model.invalid/v1", "model": "teacher-model", "provider": "other"},
    "ppt_agent": {"api_key": "test-ppt-key", "base_url": "http://ppt.invalid/v1", "model": "ppt-model", "provider": "other"},
}


class ModelConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_user_client_is_closed_without_changing_global_client(self):
        global_client = llm_module.llm_service
        custom = SimpleNamespace(client=SimpleNamespace(close=AsyncMock()))
        with patch.object(llm_module, "LLMService", return_value=custom) as factory:
            async with llm_module.use_llm_service(CONFIGS, "ppt_agent") as service:
                self.assertIs(service, custom)
            self.assertEqual(factory.call_args.kwargs["model"], "ppt-model")
            custom.client.close.assert_awaited_once()
        self.assertIs(llm_module.llm_service, global_client)
        async with llm_module.use_llm_service() as service:
            self.assertIs(service, global_client)

    async def test_custom_client_is_closed_after_failure(self):
        custom = SimpleNamespace(client=SimpleNamespace(close=AsyncMock()))
        with patch.object(llm_module, "LLMService", return_value=custom):
            with self.assertRaises(RuntimeError):
                async with llm_module.use_llm_service(CONFIGS):
                    raise RuntimeError("模拟模型失败")
        custom.client.close.assert_awaited_once()

    async def test_zero_temperature_is_preserved(self):
        response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"), finish_reason="stop")])
        create = AsyncMock(return_value=response)
        client = SimpleNamespace(base_url="http://model.invalid/v1", chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        with patch.object(llm_module, "create_openai_client", return_value=client):
            service = llm_module.LLMService(api_key="test-key", model="test-model")
            self.assertEqual(await service.chat([{"role": "user", "content": "test"}], temperature=0), "ok")
        self.assertEqual(create.call_args.kwargs["temperature"], 0)

    async def test_generators_and_word_edit_use_user_configuration(self):
        custom = SimpleNamespace(
            client=SimpleNamespace(close=AsyncMock()),
            extract_json=AsyncMock(return_value={"title": "测试课件", "slides": [{"slide_number": 1, "title": "分数"}]}),
            chat_untruncated=AsyncMock(return_value="<!doctype html><html><body>测试游戏</body></html>"),
        )
        with tempfile.TemporaryDirectory(prefix="mobao-model-test-") as directory:
            with patch.object(settings, "OUTPUT_DIR", directory), patch.object(llm_module, "LLMService", return_value=custom) as factory:
                intent = TeachingIntent(subject="数学", topic="分数")
                word = await word_generator_service.generate(intent, "session", llm_configs=CONFIGS)
                edited = await word_generator_service.generate_edit("session", {"title": "教案"}, "完善教案", llm_configs=CONFIGS)
                game = await game_generator_service.generate(intent, "session", llm_configs=CONFIGS)
                ppt = await ppt_generator_service.generate(intent, "session", llm_configs=CONFIGS)
                for manifest in (word, edited, game, ppt):
                    self.assertTrue(Path(manifest.primary).is_file())
                self.assertEqual([call.kwargs["model"] for call in factory.call_args_list], ["teacher-model"] * 3 + ["ppt-model"])
                self.assertEqual(custom.client.close.await_count, 4)

    async def test_engine_fallback_keeps_user_model_configuration(self):
        manifest = GenerationManifest(primary="test.pptx", kind="ppt")
        with patch.object(agent_module.agent_ppt_generator_service, "generate", AsyncMock(side_effect=RuntimeError("模拟 Agent 失败"))):
            with patch.object(ppt_generator_service, "generate", AsyncMock(return_value=manifest)) as template:
                result = await generate_ppt("agent", intent=TeachingIntent(), session_id="session", llm_configs=CONFIGS)
        self.assertIs(template.call_args.kwargs["llm_configs"], CONFIGS)
        self.assertEqual(result.metadata["fallback_from"], "agent")

    async def test_task_dispatch_passes_configuration_to_word_and_game(self):
        request = GenerateRequest(session_id="00000000-0000-4000-8000-000000000001")
        context = {"reference_summary": "", "rag_context": "", "llm_configs": CONFIGS}
        for kind, generator in [("word", word_generator_service), ("game", game_generator_service)]:
            with self.subTest(kind=kind), patch.object(generator, "generate", AsyncMock()) as generate:
                await generation_tasks._generate_output(kind, request, TeachingIntent(), context)
                self.assertIs(generate.call_args.kwargs["llm_configs"], CONFIGS)


class PptReviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="mobao-review-test-")
        self.addCleanup(self.directory.cleanup)
        self.workdir = Path(self.directory.name) / "work"
        self.workdir.mkdir()
        self.agent = agent_module._DeckAgent(
            workdir=self.workdir, runtime=Path(self.directory.name), client=Mock(), model="test-model",
            task_message="测试课件", intent_dict={}, blueprint={}, llm_configs=CONFIGS,
            enable_web_search=False, deadline=time.monotonic() + 60,
        )
        self.slides = [
            {"index": index, "file": f"slide_{index:02}.js", "title": f"第 {index} 页", "text": ["分数"], "issues": {}}
            for index in range(1, agent_module.MIN_SLIDES + 1)
        ]
        for slide in self.slides:
            (self.workdir / slide["file"]).write_text('module.exports = { title: "分数" };', encoding="utf-8")

    async def prepare_report(self):
        self.agent.last_report = {"slides": self.slides}
        self.agent.dirty = False
        return self.agent.last_report

    async def test_rejected_review_stays_rejected_until_content_changes(self):
        reviews = AsyncMock(side_effect=[ReviewResult(passed=False, issues=["缺少例题"]), ReviewResult(passed=True)])
        with patch.object(agent_module, "review_deck_content", reviews), patch.object(self.agent, "build", self.prepare_report):
            self.assertIn("缺少例题", await self.agent._finish({}))
            self.assertIn("缺少例题", await self.agent._finish({}))
            self.assertFalse(self.agent.finished)
            self.assertEqual(reviews.await_count, 1)
            await self.agent._edit_file({"path": "slide_01.js", "old_string": "分数", "new_string": "分数例题"})
            self.slides[0]["text"] = ["分数例题"]
            self.assertEqual(await self.agent._finish({}), "课件已完成。")
            self.assertEqual(reviews.await_count, 2)

    async def test_writing_and_deleting_invalidates_previous_approval(self):
        for method, arguments in [
            (self.agent._write_file, {"path": "theme.js", "content": "module.exports = {};"}),
            (self.agent._delete_file, {"path": "slide_01.js"}),
        ]:
            self.agent.review_result = ReviewResult(passed=True)
            self.agent.review_digest = "previous-content"
            self.agent.finished = True
            self.agent.layout_warned = True
            await method(arguments)
            self.assertIsNone(self.agent.review_result)
            self.assertIsNone(self.agent.last_report)
            self.assertFalse(self.agent.finished)
            self.assertFalse(self.agent.layout_warned)

    async def test_failed_build_discards_previous_report(self):
        await self.prepare_report()
        with patch.object(agent_module, "run_generated_script", AsyncMock(side_effect=agent_module.NodeSandboxError("构建失败"))):
            self.assertIn("构建进程异常", await self.agent._build_deck({}))
        self.assertIsNone(self.agent.last_report)
        self.assertTrue(self.agent.dirty)

    async def test_service_error_is_reported_as_skipped(self):
        llm = SimpleNamespace(model_name="test-model", ainvoke=AsyncMock(side_effect=RuntimeError("服务异常")))
        with patch.object(reviewer, "create_agent_llm", return_value=llm):
            result = await reviewer.review_deck_content(self.slides, {}, {}, CONFIGS)
        self.assertFalse(result.passed)
        self.assertTrue(result.skipped)

    async def test_reviewer_configuration_failure_is_reported_as_skipped(self):
        with patch.object(reviewer, "create_agent_llm", side_effect=RuntimeError("配置错误")):
            result = await reviewer.review_deck_content(self.slides, {}, {}, CONFIGS)
        self.assertFalse(result.passed)
        self.assertTrue(result.skipped)

    async def test_review_response_cannot_mark_itself_as_skipped(self):
        response = SimpleNamespace(content=json.dumps({"passed": False, "skipped": True, "issues": ["缺少例题"]}))
        llm = SimpleNamespace(model_name="test-model", ainvoke=AsyncMock(return_value=response))
        with patch.object(reviewer, "create_agent_llm", return_value=llm):
            result = await reviewer.review_deck_content(self.slides, {}, {}, CONFIGS)
        self.assertFalse(result.passed)
        self.assertFalse(result.skipped)

    async def test_final_export_cannot_bypass_content_review(self):
        await self.prepare_report()

        async def build(**kwargs):
            (self.workdir / "final.pptx").write_bytes(b"test")
            return agent_module.REPORT_MARKER + json.dumps({"slides": self.slides})

        with patch.object(agent_module, "run_generated_script", build), patch.object(
            agent_module, "review_deck_content", AsyncMock(return_value=ReviewResult(passed=False, issues=["教学内容错误"])),
        ):
            with self.assertRaisesRegex(agent_module.AgentPptError, "教学内容错误"):
                await agent_module.agent_ppt_generator_service._finalize(self.agent, self.workdir, "final.js", "final.pptx", "session")

    async def test_export_records_skipped_review_in_quality_metadata(self):
        await self.prepare_report()

        async def build(**kwargs):
            (self.workdir / "final.pptx").write_bytes(b"test")
            return agent_module.REPORT_MARKER + json.dumps({"slides": self.slides})

        with patch.object(settings, "OUTPUT_DIR", str(Path(self.directory.name) / "outputs")):
            with patch.object(agent_module, "run_generated_script", build), patch.object(
                agent_module, "review_deck_content", AsyncMock(return_value=ReviewResult(passed=False, skipped=True, issues=["审查服务异常"])),
            ):
                manifest = await agent_module.agent_ppt_generator_service._finalize(
                    self.agent, self.workdir, "final.js", "final.pptx", "session",
                )
        self.assertEqual(manifest.metadata["quality"]["review"]["status"], "skipped")
        self.assertEqual(manifest.metadata["quality"]["layout_issue_count"], 0)


if __name__ == "__main__":
    unittest.main()
