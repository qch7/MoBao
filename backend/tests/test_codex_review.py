"""Codex 的审查修复、拒绝回退与跳过提示回归，不调用外部模型。"""
import hashlib
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from langchain_core.runnables import RunnableLambda

from app.agents.agents.ReviewerAgent import reviewer
from app.agents.agents.ReviewerAgent.reviewer import ReviewResult
from app.agents.services import codex_ppt_generator as codex
from app.agents.services.ppt_engines import generate_ppt
from app.agents.services.ppt_generator import ppt_generator_service
from app.config import settings
from app.entity import GenerationManifest, TeachingIntent


class CodexReviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='mobao-codex-review-')
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.generator = codex.CodexPptGeneratorService()
        self.generator._workspace = self.root / 'runtime'
        self.generator._workspace_output_root = self.root / 'work'
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(settings, 'CODEX_ENABLED', True))
        self.stack.enter_context(patch.object(settings, 'OUTPUT_DIR', str(self.root / 'output')))
        self.stack.enter_context(patch.object(codex.uuid, 'uuid4', return_value=SimpleNamespace(hex='a' * 32)))
        self.calls = 0

    async def write_script(self, prompt, directory):
        self.calls += 1
        (directory / 'gen_synthetic_aaaaaaaa.js').write_text(f'revision {self.calls}', encoding='utf-8')

    async def build(self, script, directory):
        (directory / 'synthetic_aaaaaaaa.pptx').write_bytes(b'synthetic deck')

    async def generate(self):
        return await self.generator.generate(TeachingIntent(topic='synthetic'), 'synthetic-session')

    async def test_two_rejections_stop_before_build_and_last_round_does_not_edit(self):
        with patch.object(self.generator, '_run_codex', AsyncMock(side_effect=self.write_script)) as cli, \
             patch.object(self.generator, '_run_node', AsyncMock()) as node, \
             patch.object(codex, 'review_js_code', AsyncMock(return_value=ReviewResult(passed=False, issues=['教学错误']))):
            with self.assertRaises(codex.CodexReviewRejected):
                await self.generate()
        self.assertEqual(cli.await_count, 2)
        node.assert_not_awaited()

    async def test_repaired_script_is_reviewed_before_export(self):
        reviews = [ReviewResult(passed=False, issues=['修正内容']), ReviewResult(passed=True)]
        with patch.object(self.generator, '_run_codex', AsyncMock(side_effect=self.write_script)), \
             patch.object(self.generator, '_run_node', AsyncMock(side_effect=self.build)), \
             patch.object(codex, 'review_js_code', AsyncMock(side_effect=reviews)) as review:
            manifest = await self.generate()
        self.assertEqual([call.kwargs['js_code'] for call in review.await_args_list], ['revision 1', 'revision 2'])
        quality = manifest.metadata['quality']['review']
        self.assertEqual(quality['status'], 'passed')
        self.assertEqual(quality['script_sha256'], hashlib.sha256(b'revision 2').hexdigest())
        self.assertTrue(Path(manifest.primary).is_file())

    async def test_reviewer_unavailable_exports_with_skipped_status(self):
        with patch.object(self.generator, '_run_codex', AsyncMock(side_effect=self.write_script)) as cli, \
             patch.object(self.generator, '_run_node', AsyncMock(side_effect=self.build)), \
             patch.object(codex, 'review_js_code', AsyncMock(return_value=ReviewResult(passed=False, skipped=True, issues=['服务不可用']))):
            manifest = await self.generate()
        self.assertEqual(cli.await_count, 1)
        self.assertEqual(manifest.metadata['quality']['review']['status'], 'skipped')

    async def test_initial_timeout_records_skipped_review(self):
        async def timeout(prompt, directory):
            await self.write_script(prompt, directory)
            raise codex.CodexTimeoutError('synthetic timeout')

        with patch.object(self.generator, '_run_codex', AsyncMock(side_effect=timeout)), \
             patch.object(self.generator, '_run_node', AsyncMock(side_effect=self.build)), \
             patch.object(codex, 'review_js_code', AsyncMock()) as review:
            manifest = await self.generate()
        review.assert_not_awaited()
        self.assertEqual(manifest.metadata['quality']['review']['status'], 'skipped')

    async def test_timed_out_fix_still_requires_review(self):
        async def fix_timeout(prompt, directory):
            await self.write_script(prompt, directory)
            if self.calls == 2:
                raise codex.CodexTimeoutError('synthetic fix timeout')

        with patch.object(self.generator, '_run_codex', AsyncMock(side_effect=fix_timeout)), \
             patch.object(self.generator, '_run_node', AsyncMock(side_effect=self.build)), \
             patch.object(codex, 'review_js_code', AsyncMock(side_effect=[ReviewResult(passed=False), ReviewResult(passed=True)])) as review:
            await self.generate()
        self.assertEqual(review.await_args_list[-1].kwargs['js_code'], 'revision 2')

    async def test_js_reviewer_configuration_error_is_skipped(self):
        with patch.object(reviewer, 'create_agent_llm', side_effect=RuntimeError('synthetic configuration error')):
            result = await reviewer.review_js_code('synthetic', {}, {})
        self.assertTrue(result.skipped)
        self.assertFalse(result.passed)

    async def test_review_payload_cannot_bypass_rejection_by_claiming_skipped(self):
        model = RunnableLambda(lambda prompt: '{"passed":false,"skipped":true,"issues":["synthetic rejection"]}')
        with patch.object(reviewer, 'create_agent_llm', return_value=model):
            result = await reviewer.review_js_code('synthetic', {}, {})
        self.assertFalse(result.passed)
        self.assertFalse(result.skipped)

    async def test_rejected_codex_deck_falls_back_with_reason(self):
        manifest = GenerationManifest(primary='synthetic.pptx', kind='ppt', metadata={
            'quality': {'review': {'status': 'skipped', 'issues': ['模板未审查']}},
        })
        with patch.object(codex.codex_ppt_generator_service, 'generate', AsyncMock(side_effect=codex.CodexReviewRejected('synthetic rejection'))), \
             patch.object(ppt_generator_service, 'generate', AsyncMock(return_value=manifest)):
            result = await generate_ppt('codex', intent=TeachingIntent(), session_id='synthetic-session')
        self.assertEqual(result.metadata['engine'], 'python-pptx')
        self.assertEqual(result.metadata['fallback_from'], 'codex')
        self.assertIn('rejection', result.metadata['fallback_reason'])
        self.assertEqual(result.metadata['quality']['review']['status'], 'skipped')
