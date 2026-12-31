import unittest

from app.agents.agents.ArchitectAgent.architect import ArchitectOutput, _merge_intent


class ArchitectIntentTests(unittest.TestCase):
    def test_changes_are_merged_and_other_fields_kept(self):
        intent = {"duration": "45分钟", "topic": "浮力", "is_complete": True}
        merged = _merge_intent(intent, {"duration": "40分钟"})
        self.assertEqual(merged, {"duration": "40分钟", "topic": "浮力", "is_complete": True})
        self.assertEqual(intent["duration"], "45分钟")

    def test_unknown_empty_or_invalid_changes_are_ignored(self):
        intent = {"duration": "45分钟", "key_points": ["原理"], "is_complete": True}
        updates = {"is_complete": False, "unknown": "x", "duration": None, "key_points": "不是列表"}
        self.assertEqual(_merge_intent(intent, updates), intent)

    def test_updates_are_optional(self):
        self.assertEqual(ArchitectOutput(title="t", structure=[], requirements="").intent_updates, {})


if __name__ == "__main__":
    unittest.main()
