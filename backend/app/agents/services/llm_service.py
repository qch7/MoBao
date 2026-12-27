"""大语言模型服务 - 封装 OpenAI 兼容接口调用"""
import json
import logging
from typing import List, Dict, Optional, AsyncGenerator
from openai import AsyncOpenAI
from app.config import settings
from app.agents.core.http_clients import shared_async_http, shared_sync_http

logger = logging.getLogger(__name__)


class LLMService:
    """大语言模型服务，支持所有 OpenAI 兼容 API（DeepSeek / 通义千问 / GLM 等）"""

    # 已知支持 response_format=json_object 的模型前缀
    _JSON_MODE_SUPPORTED = ("deepseek", "gpt-4", "gpt-3.5", "qwen-max", "qwen-plus", "qwen3", "glm-4.7")

    def __init__(self, api_key: str = None, base_url: str = None, model: str = None, provider: str = None):
        """初始化 LLM 服务
        
        Args:
            api_key: 可选，覆盖 .env 的 LLM_API_KEY
            base_url: 可选，覆盖 .env 的 LLM_BASE_URL
            model: 可选，覆盖 .env 的 LLM_MODEL
            provider: 可选，覆盖 .env 的 LLM_PROVIDER
        """
        self.provider = provider or settings.LLM_PROVIDER
        actual_key = api_key or settings.LLM_API_KEY
        actual_url = base_url or settings.LLM_BASE_URL

        if not actual_key:
            logger.error("LLM_API_KEY 未配置！请在 .env 文件中设置 LLM_API_KEY")
            raise ValueError("LLM_API_KEY 未配置，请检查 .env 文件")
        self.client = AsyncOpenAI(
            api_key=actual_key,
            base_url=actual_url,
            http_client=shared_async_http,
        )
        self.model = model or settings.LLM_MODEL
        logger.info(
            f"LLM服务初始化完成 | 供应商: {self.provider} | 模型: {self.model} | "
            f"Base URL: {actual_url} | API Key: {actual_key[:8]}***"
        )

    def _supports_json_mode(self) -> bool:
        """检查当前模型是否支持 response_format=json_object"""
        model_lower = self.model.lower()
        return any(model_lower.startswith(prefix) for prefix in self._JSON_MODE_SUPPORTED)

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None,
        max_tokens: int = None,
        response_format: Optional[Dict] = None,
    ) -> str:
        """发送对话请求，返回完整响应"""
        try:
            has_image_payload = False
            for message in messages:
                content = message.get("content")
                if isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict) and item.get("type") in ("image_url", "input_image"):
                            has_image_payload = True
                            break
                if has_image_payload:
                    break

            logger.info(
                "LLM chat request | provider=%s | model=%s | base_url=%s | message_count=%s | has_image_payload=%s | response_format=%s",
                self.provider,
                self.model,
                self.client.base_url,
                len(messages),
                has_image_payload,
                bool(response_format),
            )
            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature or settings.LLM_TEMPERATURE,
                "max_tokens": max_tokens or settings.LLM_MAX_TOKENS,
            }
            if response_format and self._supports_json_mode():
                kwargs["response_format"] = response_format

            response = await self.client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content
            logger.info(
                "LLM chat response | provider=%s | model=%s | result_length=%s | preview=%s",
                self.provider,
                self.model,
                len(content or ""),
                (content or "")[:200],
            )
            return content
        except Exception as e:
            logger.error(f"LLM调用失败 [{self.provider}/{self.model}]: {e}")
            raise

    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None,
    ) -> AsyncGenerator[str, None]:
        """流式对话，逐token返回"""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
                stream=True,
            )
            async for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"LLM流式调用失败 [{self.provider}/{self.model}]: {e}")
            raise

    async def extract_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
    ) -> dict:
        """让大模型返回 JSON 格式的结构化数据"""
        # 对于不支持 json_object 模式的模型，在 prompt 中强化 JSON 输出要求
        if not self._supports_json_mode():
            messages = [
                msg if msg["role"] != "system"
                else {**msg, "content": msg["content"] + "\n\n【重要】你必须且只能返回合法的JSON格式，不要包含任何其他文字说明。"}
                for msg in messages
            ]

        result = await self.chat(
            messages=messages,
            temperature=temperature,
            response_format={"type": "json_object"},
        )
        try:
            return json.loads(result)
        except json.JSONDecodeError:
            # 尝试从回答中提取 JSON
            start = result.find("{")
            end = result.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(result[start:end])
            raise ValueError(f"无法解析LLM返回的JSON: {result[:200]}")

    async def get_embedding(self, text: str) -> List[float]:
        """获取文本的向量嵌入"""
        try:
            client = AsyncOpenAI(
                api_key=settings.EMBEDDING_API_KEY or settings.LLM_API_KEY,
                base_url=settings.EMBEDDING_BASE_URL or settings.LLM_BASE_URL,
                http_client=shared_async_http,
            )
            response = await client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=text,
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Embedding调用失败: {e}")
            raise


# 全局实例（使用 .env 默认配置，作为回退）
llm_service = LLMService()


async def get_active_llm_configs_for_user(user_id, db) -> Dict[str, Dict[str, str]]:
    """获取用户所有处于激活状态的 LLM 配置

    返回扁平字典，Agent 可直接通过 llm_configs.get("supervisor") 获取文本模型配置。
    - text 类型:  configs["supervisor"]  = { api_key, base_url, model, provider }
    - 多模态类型: configs["default:image"] = { api_key, base_url, model, provider }
    """
    from sqlalchemy import select
    from app.entity.db import DBUserApiKey

    result = await db.execute(
        select(DBUserApiKey)
        .where(DBUserApiKey.user_id == user_id, DBUserApiKey.is_active == True)
    )
    active_keys = result.scalars().all()

    configs = {}
    for key in active_keys:
        entry = {
            "api_key": key.api_key,
            "base_url": key.base_url,
            "model": key.model_name,
            "provider": key.provider,
        }

        if key.model_type == "text":
            # 文本模型直接用 config_type 做 key，如 "default", "supervisor"
            flat_key = key.config_type
        else:
            # 多模态模型用复合 key，如 "default:image", "default:embedding"
            flat_key = f"{key.config_type}:{key.model_type}"

        configs[flat_key] = entry
        logger.info(
            f"加载用户 LLM 配置 | key: {flat_key} | "
            f"供应商: {key.provider_name} | 模型: {key.model_name}"
        )

    return configs

