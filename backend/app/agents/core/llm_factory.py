from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI, DefaultHttpxClient

from app.agents.core.model_config import resolve_model_config
from app.agents.core.openai_client import SharedCertAsyncClient, create_openai_client, shared_ssl_context
from app.config import settings


def create_agent_llm(state: dict, role: str) -> ChatOpenAI:
    config = resolve_model_config(state.get("llm_configs"), role)
    return ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=config.model,
        api_key=config.api_key,
        base_url=config.base_url,
        streaming=settings.ENABLE_STREAMING,
        http_client=DefaultHttpxClient(verify=shared_ssl_context()),
        http_async_client=SharedCertAsyncClient(),
    )


def create_native_client(state: dict, role: str) -> tuple[AsyncOpenAI, str]:
    """返回 (原生 OpenAI 客户端, 模型名)，用于需要思考过程等 LangChain 不支持的字段时。"""
    config = resolve_model_config(state.get("llm_configs"), role)
    return create_openai_client(api_key=config.api_key, base_url=config.base_url), config.model
