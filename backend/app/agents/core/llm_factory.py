from langchain_openai import ChatOpenAI

from app.config import settings
from app.agents.core.http_clients import shared_async_http, shared_sync_http


def create_agent_llm(state: dict, role: str) -> ChatOpenAI:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    return ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
        streaming=settings.ENABLE_STREAMING,
        http_client=shared_sync_http,
        http_async_client=shared_async_http,
    )
