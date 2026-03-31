from langchain_openai import ChatOpenAI
from langchain_core.callbacks import AsyncCallbackHandler

from app.config import settings


class StreamingCallbackHandler(AsyncCallbackHandler):
    def __init__(self):
        self.tokens = []

    async def on_llm_new_token(self, token: str, **kwargs):
        # 每产生一个新 token 就会触发这里
        self.tokens.append(token)


def create_agent_llm(state: dict, role: str, streaming: bool = False, callbacks: list = None) -> ChatOpenAI:
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get(role) or llm_configs.get("default") or {}
    
    if streaming and not callbacks:
        callbacks = [StreamingCallbackHandler()]
    
    return ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
        streaming=streaming,
        callbacks=callbacks,
    )
