import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.agents.services import editor_ppt_generator as editor
from app.agents.services.patch_utils import PatchError, apply_blocks

SOURCE = '// ===== slide_01.js =====\n  addText("浮力");\n  addText("页脚");\n'


class ApplyBlocksTests(unittest.TestCase):
    def test_marker_length_may_vary(self):
        for start, end in (("<<<<", ">>>>"), ("<<", ">>>>"), ("<<<<<<<", ">>>>>>>")):
            blocks = f'{start}\n  addText("浮力");\n====\n  addText("神奇的浮力");\n{end}'
            self.assertIn("神奇的浮力", apply_blocks(SOURCE, blocks))

    def test_multiple_blocks_deletion_and_separator_comment(self):
        blocks = (
            '说明\n<<<<\n// ===== slide_01.js =====\n  addText("浮力");\n====\n// ===== slide_01.js =====\n  addText("新");\n>>>>\n'
            '<<<<\n  addText("页脚");\n====\n>>>>\n'
        )
        self.assertEqual(apply_blocks(SOURCE, blocks).strip(), '// ===== slide_01.js =====\n  addText("新");')

    def test_unmatched_block_fails(self):
        with self.assertRaises(PatchError):
            apply_blocks(SOURCE, "<<<<\n不存在\n====\nx\n>>>>")

    def test_incomplete_block_is_not_treated_as_full_code(self):
        with self.assertRaises(PatchError):
            apply_blocks(SOURCE, "```\n<<<<\nabc\nxyz\n```")


class EditRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_model_is_asked_again_when_block_does_not_match(self):
        good = '<<<<\n  addText("浮力");\n====\n  addText("新标题");\n>>>>'
        llm = SimpleNamespace(ainvoke=AsyncMock(side_effect=[
            SimpleNamespace(content="<<<<\n不存在\n====\nx\n>>>>"), SimpleNamespace(content=good),
        ]))
        with patch.object(editor, "create_agent_llm", return_value=llm):
            result = await editor.editor_ppt_generator_service._generate_patch_and_apply(SOURCE, "改标题", None)
        self.assertIn("新标题", result)
        self.assertEqual(llm.ainvoke.await_count, 2)


if __name__ == "__main__":
    unittest.main()
