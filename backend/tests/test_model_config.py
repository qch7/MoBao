"""模型配置解析：角色优先级、默认值，以及服务器 Key 不外泄。"""
import unittest
from unittest.mock import patch

from app.agents.core.model_config import resolve_model_config
from app.config import settings


class ModelConfigTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("LLM_API_KEY", "server-key"), ("LLM_BASE_URL", "https://server.example/v1"), ("LLM_MODEL", "server-model")):
            item = patch.object(settings, name, value)
            item.start()
            self.addCleanup(item.stop)

    def test_role_then_default_then_server(self):
        configs = {"default": {"api_key": "a", "model": "general"}, "supervisor": {"api_key": "b", "model": "router"}}
        self.assertEqual(resolve_model_config(configs, "supervisor").model, "router")
        self.assertEqual(resolve_model_config(configs, "interviewer").model, "general")
        server = resolve_model_config({}, "ppt_agent", server_model="ppt-model")
        self.assertEqual((server.api_key, server.model, server.is_user_config), ("server-key", "ppt-model", False))
        self.assertEqual(resolve_model_config(None).model, "server-model")

    def test_server_key_is_never_sent_to_a_user_supplied_address(self):
        config = resolve_model_config({"default": {"api_key": "", "base_url": "https://user.example/v1"}})
        self.assertEqual((config.api_key, config.base_url), ("server-key", "https://server.example/v1"))


if __name__ == "__main__":
    unittest.main()
