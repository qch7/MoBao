"""大语言模型服务 - 封装 OpenAI 兼容接口调用"""
import json
import logging
from contextlib import asynccontextmanager
from typing import List, Dict, Optional, AsyncGenerator, Tuple
from openai import NotFoundError
from app.agents.core.json_utils import LLMJSONError, parse_llm_json
from app.agents.core.model_config import resolve_model_config
from app.agents.core.openai_client import create_openai_client
from app.config import settings

logger = logging.getLogger(__name__)


# 已知支持 response_format=json_object 的模型前缀
_JSON_MODE_PREFIXES = ("deepseek", "gpt-4", "gpt-3.5", "qwen-max", "qwen-plus", "qwen3", "glm-4.7")


def supports_json_mode(model: Optional[str]) -> bool:
    """模型是否支持 OpenAI 兼容的 response_format=json_object。"""
    model_lower = (model or "").lower()
    return any(model_lower.startswith(prefix) for prefix in _JSON_MODE_PREFIXES)


class LLMService:
    """大语言模型服务，支持所有 OpenAI 兼容 API（DeepSeek / 通义千问 / GLM 等）"""

    _JSON_MODE_SUPPORTED = _JSON_MODE_PREFIXES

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

        self._api_key, self._base_url = actual_key, actual_url
        self._client = None
        self.model = model or settings.LLM_MODEL
        self._embedding_unavailable: Optional[str] = None
        logger.info(
            f"LLM服务初始化完成 | 供应商: {self.provider} | 模型: {self.model} | "
            f"Base URL: {actual_url}"
        )

    @property
    def client(self):
        """首次调用模型时才创建，未配置 LLM_API_KEY 时应用仍可启动（用户可使用自己的 Key）。"""
        if self._client is None:
            if not self._api_key:
                raise ValueError("服务器未配置 LLM_API_KEY，请在 .env 中设置，或在个人中心配置自己的模型")
            self._client = create_openai_client(self._api_key, self._base_url)
        return self._client

    def _supports_json_mode(self) -> bool:
        """检查当前模型是否支持 response_format=json_object"""
        return supports_json_mode(self.model)

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None,
        max_tokens: int = None,
        response_format: Optional[Dict] = None,
    ) -> str:
        """发送对话请求，返回完整响应"""
        content, _ = await self._complete(messages, temperature, max_tokens, response_format)
        return content

    async def _complete(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None,
        max_tokens: int = None,
        response_format: Optional[Dict] = None,
    ) -> Tuple[str, Optional[str]]:
        """发送对话请求，返回 (内容, finish_reason)。finish_reason == "length" 表示输出被截断。"""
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
                "temperature": settings.LLM_TEMPERATURE if temperature is None else temperature,
                "max_tokens": max_tokens or settings.LLM_MAX_TOKENS,
            }
            if response_format and self._supports_json_mode():
                kwargs["response_format"] = response_format

            response = await self.client.chat.completions.create(**kwargs)
            choice = response.choices[0]
            content = choice.message.content or ""
            logger.info(
                "LLM chat response | provider=%s | model=%s | finish_reason=%s | result_length=%s | preview=%s",
                self.provider,
                self.model,
                choice.finish_reason,
                len(content),
                content[:200],
            )
            return content, choice.finish_reason
        except Exception as e:
            logger.error(f"LLM调用失败 [{self.provider}/{self.model}]: {e}")
            raise

    async def chat_untruncated(
        self,
        messages: List[Dict[str, str]],
        temperature: float = None,
        max_tokens: int = None,
    ) -> str:
        """生成必须完整的长文本。推理模型的思考过程也占输出额度，被截断时加大 max_tokens 重试，仍截断则抛错。"""
        max_tokens = max_tokens or settings.LLM_MAX_TOKENS
        while True:
            content, finish_reason = await self._complete(messages, temperature, max_tokens)
            if finish_reason != "length":
                return content
            next_tokens = min(max_tokens * 2, settings.LLM_MAX_TOKENS_RETRY_CAP)
            if next_tokens <= max_tokens:
                raise ValueError(f"模型输出超过 {max_tokens} tokens 被截断，可调大 LLM_MAX_TOKENS_RETRY_CAP")
            logger.warning("LLM 输出被截断（max_tokens=%s），加大到 %s 重试", max_tokens, next_tokens)
            max_tokens = next_tokens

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
                temperature=settings.LLM_TEMPERATURE if temperature is None else temperature,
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
        """让大模型返回 JSON 格式的结构化数据。

        - 输出被截断（finish_reason=length）时，加大 max_tokens 重试；
        - 返回内容不是合法 JSON 时，先本地修复（未转义引号等），仍失败则把错误告诉模型重试一次。
        """
        # 对于不支持 json_object 模式的模型，在 prompt 中强化 JSON 输出要求
        if not self._supports_json_mode():
            messages = [
                msg if msg["role"] != "system"
                else {**msg, "content": msg["content"] + "\n\n【重要】你必须且只能返回合法的JSON格式，不要包含任何其他文字说明。"}
                for msg in messages
            ]

        max_tokens = settings.LLM_MAX_TOKENS
        conversation = list(messages)
        repaired_once = False
        while True:
            result, finish_reason = await self._complete(
                messages=conversation,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
            if finish_reason == "length":
                next_tokens = min(max_tokens * 2, settings.LLM_MAX_TOKENS_RETRY_CAP)
                if next_tokens > max_tokens:
                    logger.warning(
                        "LLM JSON 输出被截断（max_tokens=%s），提高到 %s 后重试", max_tokens, next_tokens
                    )
                    max_tokens = next_tokens
                    continue
                raise LLMJSONError(
                    f"模型输出超过 {max_tokens} tokens 被截断，可调大 LLM_MAX_TOKENS_RETRY_CAP"
                )
            try:
                return parse_llm_json(result)
            except LLMJSONError as exc:
                if repaired_once:
                    raise
                repaired_once = True
                logger.warning("LLM 返回的 JSON 无法解析，要求模型修正后重试: %s", exc)
                conversation = list(messages) + [
                    {"role": "assistant", "content": result},
                    {
                        "role": "user",
                        "content": (
                            f"上面的输出不是合法 JSON（{exc}）。请重新输出完整、合法的 JSON，"
                            "不要包含任何其他文字；字符串内部如需引号请使用中文引号「」或写成 \\\"。"
                        ),
                    },
                ]

    def reset_embedding_availability(self):
        """显式重建索引时允许重新探测此前失败的接口。"""
        self._embedding_unavailable = None

    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """一次请求获取多段文本的向量，返回顺序与输入一致"""
        if self._embedding_unavailable:
            raise RuntimeError(self._embedding_unavailable)
        try:
            async with create_openai_client(
                settings.EMBEDDING_API_KEY or settings.LLM_API_KEY,
                settings.EMBEDDING_BASE_URL or settings.LLM_BASE_URL,
            ) as client:
                response = await client.embeddings.create(
                    model=settings.EMBEDDING_MODEL,
                    input=texts,
                )
            vectors = [item.embedding for item in sorted(response.data, key=lambda item: item.index)]
            if len(vectors) != len(texts):
                raise ValueError(f"向量接口返回数量不符：请求 {len(texts)} 段，返回 {len(vectors)} 段")
            return vectors
        except NotFoundError as e:
            # 供应商没有 embedding 接口（如 DeepSeek），后续调用直接跳过，避免每次请求都报错
            base_url = settings.EMBEDDING_BASE_URL or settings.LLM_BASE_URL
            self._embedding_unavailable = (
                f"Embedding 接口不可用（{base_url} 返回 404）。DeepSeek 等不提供 embedding 的供应商，"
                "请单独配置 EMBEDDING_API_KEY / EMBEDDING_BASE_URL / EMBEDDING_MODEL；"
                "在此之前知识库检索、会话 RAG 和长期记忆检索将被跳过"
            )
            logger.error(self._embedding_unavailable)
            raise RuntimeError(self._embedding_unavailable) from e
        except Exception as e:
            logger.error(f"Embedding调用失败: {e}")
            raise


# 全局实例（使用 .env 默认配置，作为回退）
llm_service = LLMService()


@asynccontextmanager
async def use_llm_service(llm_configs=None, role="default"):
    """按用户配置创建本次调用的客户端，调用结束后释放连接。"""
    config = resolve_model_config(llm_configs, role)
    if not config.is_user_config:
        yield llm_service
        return
    service = LLMService(
        api_key=config.api_key, base_url=config.base_url, model=config.model, provider=config.provider,
    )
    try:
        yield service
    finally:
        await service.client.close()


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

