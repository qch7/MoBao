from langchain_openai import ChatOpenAI
from openai import DefaultHttpxClient

from app.agents.core.openai_client import SharedCertAsyncClient, shared_ssl_context
from app.config import settings


def create_agent_llm(state: dict, role: str) -> ChatOpenAI:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    return ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
        streaming=settings.ENABLE_STREAMING,
        http_client=DefaultHttpxClient(verify=shared_ssl_context()),
        http_async_client=SharedCertAsyncClient(),
    )
