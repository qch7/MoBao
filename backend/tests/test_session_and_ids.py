"""会话标题规则、意图完整性判断与路径编号校验。"""
import unittest
from types import SimpleNamespace

import httpx
from fastapi import APIRouter, Depends, FastAPI

from app.agents.core.intent import find_missing_fields
from app.agents.services.dialog_service import _derive_session_title, refreshed_session_title
from app.routers.path_ids import reject_malformed_ids

INTENT = {"subject": "数学", "topic": "分数", "grade_level": "小学"}


class SessionTitleTests(unittest.TestCase):
    def test_manual_title_wins_over_intent(self):
        session = SimpleNamespace(title="公开课试讲", teaching_intent={"subject": "数学"})
        self.assertEqual(_derive_session_title(session), "公开课试讲")
        self.assertIsNone(refreshed_session_title(session, INTENT))

    def test_generated_title_keeps_following_the_intent(self):
        session = SimpleNamespace(title="新课件对话", teaching_intent=None)
        self.assertEqual(refreshed_session_title(session, {"subject": "数学"}), "数学")
        session = SimpleNamespace(title="数学", teaching_intent={"subject": "数学"})
        self.assertEqual(refreshed_session_title(session, INTENT), "小学 - 数学 - 分数")

    def test_missing_intent_fields(self):
        self.assertIn("课时", find_missing_fields(INTENT))
        complete = {**INTENT, "duration": "1 课时", "teaching_goals": ["理解"], "knowledge_points": ["通分"]}
        self.assertEqual(find_missing_fields(complete), [])


class PathIdTests(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_ids_return_404(self):
        router = APIRouter(dependencies=[Depends(reject_malformed_ids)])

        @router.get("/items/{item_id}")
        async def item(item_id: str):
            return {"id": item_id}

        app = FastAPI()
        app.include_router(router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            self.assertEqual((await client.get("/items/not-a-uuid")).status_code, 404)
            self.assertEqual((await client.get("/items/3f0f7a3e-0a39-4d0b-9b57-0d8a1f0c9f11")).status_code, 200)


if __name__ == "__main__":
    unittest.main()
