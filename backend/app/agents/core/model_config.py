"""模型配置的唯一解析入口：优先用户为该角色激活的配置，其次用户的默认配置，最后是服务器 .env。"""
from dataclasses import dataclass
from typing import Any, Mapping, Optional

from app.config import settings


@dataclass(frozen=True)
class ModelConfig:
    api_key: str
    base_url: str
    model: str
    provider: str
    is_user_config: bool


def as_model_config(config: Optional[Mapping[str, Any]], *, server_model: Optional[str] = None) -> ModelConfig:
    """没有 Key 的配置整体忽略，绝不把服务器的 Key 发往用户填写的地址。"""
    if config and config.get("api_key"):
        return ModelConfig(
            api_key=config["api_key"],
            base_url=config.get("base_url") or settings.LLM_BASE_URL,
            model=config.get("model") or settings.LLM_MODEL,
            provider=config.get("provider") or settings.LLM_PROVIDER,
            is_user_config=True,
        )
    return ModelConfig(
        api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL,
        model=server_model or settings.LLM_MODEL, provider=settings.LLM_PROVIDER, is_user_config=False,
    )


def select_user_config(llm_configs: Optional[Mapping[str, Any]], role: str = "default") -> Optional[Mapping[str, Any]]:
    configs = llm_configs or {}
    return configs.get(role) or configs.get("default")


def resolve_model_config(
    llm_configs: Optional[Mapping[str, Any]], role: str = "default", *, server_model: Optional[str] = None,
) -> ModelConfig:
    return as_model_config(select_user_config(llm_configs, role), server_model=server_model)
