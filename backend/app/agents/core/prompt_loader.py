from functools import lru_cache
from pathlib import Path


SOUL_PATH = Path(__file__).resolve().parent.parent / "prompts" / "SOUL.md"


@lru_cache(maxsize=1)
def _load_sections() -> dict[str, str]:
    content = SOUL_PATH.read_text(encoding="utf-8")
    sections: dict[str, list[str]] = {}
    current_key: str | None = None

    for line in content.splitlines():
        if line.startswith("## "):
            current_key = line[3:].strip()
            sections[current_key] = []
            continue
        if current_key is not None:
            sections[current_key].append(line)

    return {key: "\n".join(lines).strip() for key, lines in sections.items()}


def load_prompt_section(section: str) -> str:
    sections = _load_sections()
    try:
        return sections[section]
    except KeyError as exc:
        available = ", ".join(sorted(sections))
        raise KeyError(f"Unknown SOUL section: {section}. Available: {available}") from exc
