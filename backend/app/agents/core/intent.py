"""教学意图的完整性判断，供路由和访谈节点共用。"""

REQUIRED_INTENT_FIELDS = {
    "subject": "学科",
    "topic": "主题",
    "grade_level": "学段",
    "duration": "课时",
    "teaching_goals": "教学目标",
    "knowledge_points": "知识点",
}


def find_missing_fields(intent: dict) -> list[str]:
    missing_fields: list[str] = []
    for key, label in REQUIRED_INTENT_FIELDS.items():
        value = intent.get(key)
        if isinstance(value, list):
            if not value:
                missing_fields.append(label)
            continue
        if not value:
            missing_fields.append(label)
    return missing_fields
