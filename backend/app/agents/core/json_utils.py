"""解析大模型返回的 JSON：去掉代码块、截取对象、修复字符串里未转义的引号。

模型（尤其是中文内容）经常在字符串值里直接写英文双引号，例如
    "page_title": "情境引入：一个"量不出来"的长度"
这会让整段 JSON 失效。这里按"引号后面紧跟的字符"判断它是不是字符串的结束引号，
不是的话就转义掉，覆盖绝大多数此类输出。
"""

from __future__ import annotations

import json
import re
from typing import Any

_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*([\s\S]*?)```")
# 字符串结束引号之后（跳过空白）只可能出现这些字符
_CLOSERS = set(",:}]")


class LLMJSONError(ValueError):
    """模型输出无法解析为 JSON。"""


def _strip_fence(text: str) -> str:
    match = _FENCE_RE.search(text)
    return match.group(1).strip() if match else text.strip()


def _outer_object(text: str) -> str:
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


def repair_unescaped_quotes(text: str) -> str:
    """转义 JSON 字符串内部未转义的双引号。"""
    out: list[str] = []
    in_string = False
    escaped = False
    length = len(text)
    for i, ch in enumerate(text):
        if not in_string:
            out.append(ch)
            if ch == '"':
                in_string = True
            continue
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            continue
        if ch == '"':
            j = i + 1
            while j < length and text[j] in " \t\r\n":
                j += 1
            if j >= length or text[j] in _CLOSERS:
                out.append(ch)
                in_string = False
            else:
                out.append('\\"')
            continue
        if ch in "\r\n":
            # 字符串里的裸换行也是非法的
            out.append("\\n" if ch == "\n" else "")
            continue
        out.append(ch)
    return "".join(out)


def parse_llm_json(text: str) -> Any:
    """依次尝试：原文 → 去代码块 → 截取最外层对象 → 修复引号。全部失败抛 LLMJSONError。"""
    if not text or not text.strip():
        raise LLMJSONError("模型返回为空")

    candidates = []
    for candidate in (text.strip(), _strip_fence(text), _outer_object(_strip_fence(text))):
        if candidate not in candidates:
            candidates.append(candidate)

    first_error: Exception | None = None
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as exc:
            first_error = first_error or exc

    try:
        return json.loads(repair_unescaped_quotes(candidates[-1]))
    except json.JSONDecodeError:
        pass

    raise LLMJSONError(f"无法解析模型返回的 JSON：{first_error}")
