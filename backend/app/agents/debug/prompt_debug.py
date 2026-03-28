import logging
from typing import Any

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.syntax import Syntax
except Exception:  # pragma: no cover
    Console = None
    Panel = None
    Syntax = None

from app.config import settings

logger = logging.getLogger(__name__)
console = Console(stderr=True, soft_wrap=True) if Console else None


def _truncate(text: str) -> str:
    limit = settings.PROMPT_DEBUG_MAX_CHARS
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n\n... [truncated {len(text) - limit} chars]"


def _stringify_messages(messages: list[Any]) -> str:
    parts: list[str] = []
    for index, message in enumerate(messages, 1):
        role = getattr(message, "type", message.__class__.__name__)
        content = getattr(message, "content", str(message))
        if isinstance(content, list):
            content = str(content)
        parts.append(f"[{index}] role={role}\n{content}")
    return "\n\n".join(parts)


def render_agent_prompt(agent_name: str, messages: list[Any]) -> None:
    """Pretty-print the final prompt messages passed into an agent LLM call."""
    if not settings.PROMPT_DEBUG_ENABLED:
        return

    rendered = _truncate(_stringify_messages(messages))
    if console and Panel and Syntax:
        console.print(
            Panel(
                Syntax(rendered, "markdown", theme="monokai", word_wrap=True),
                title=f"Agent Prompt: {agent_name}",
                border_style="cyan",
            )
        )
    else:
        logger.info("Agent Prompt [%s]\n%s", agent_name, rendered)
