"""
技能层共享的异步 LLM 工具函数。

提供文本分块、关键词提取、单次对话和分块摘要等能力，
使用 AsyncOpenAI 复用项目全局 LLM 配置。
"""

from __future__ import annotations

import logging
from difflib import get_close_matches
from typing import List

from openai import AsyncOpenAI

from app.config import settings
from app.agents.core.http_clients import shared_async_http, shared_sync_http

logger = logging.getLogger(__name__)


def _resolve_llm_config(llm_config: dict | None = None) -> dict:
    """从传入配置或项目全局 settings 中解析 LLM 连接参数。"""
    cfg = llm_config or {}
    return {
        "api_key": cfg.get("api_key") or settings.LLM_API_KEY,
        "base_url": cfg.get("base_url") or settings.LLM_BASE_URL,
        "model": cfg.get("model") or settings.LLM_MODEL,
    }


# ── 纯函数 ──────────────────────────────────────────────────


def split_text_for_llm(text: str, max_chars: int = 10000) -> List[str]:
    """将长文本按自然段落/句子边界切分为适合 LLM 处理的块。"""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: List[str] = []
    start = 0
    total = len(cleaned)
    min_keep = max_chars // 2

    while start < total:
        end = min(start + max_chars, total)
        if end < total:
            window = cleaned[start:end]
            cut_points = [
                window.rfind("\n\n"),
                window.rfind("\n"),
                window.rfind("。"),
                window.rfind(". "),
                window.rfind(" "),
            ]
            cut = max(cut_points)
            if cut >= min_keep:
                end = start + cut + 1

        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end

    return chunks


def extract_relevant_text(fulltext: str, keywords: List[str]) -> str:
    """从文本中提取与关键词相关的段落。"""
    parts = [p.strip() for p in fulltext.splitlines() if p.strip()]
    matches: List[str] = []

    for part in parts:
        if any(k in part for k in keywords):
            matches.append(part)
    if matches:
        return "\n".join(matches)

    for keyword in keywords:
        close = get_close_matches(keyword, parts, n=5, cutoff=0.6)
        for item in close:
            if item not in matches:
                matches.append(item)
    return "\n".join(matches)


# ── 异步 LLM 调用 ───────────────────────────────────────────


async def chat_once(
    system_prompt: str,
    user_prompt: str,
    llm_config: dict | None = None,
) -> str:
    """单次 LLM 对话调用。"""
    cfg = _resolve_llm_config(llm_config)
    client = AsyncOpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"], http_client=shared_async_http)
    response = await client.chat.completions.create(
        model=cfg["model"],
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=settings.LLM_TEMPERATURE,
        max_tokens=settings.LLM_MAX_TOKENS,
    )
    return response.choices[0].message.content or ""


async def summarize_with_llm(
    text: str,
    task_hint: str,
    llm_config: dict | None = None,
) -> str:
    """
    对长文本进行分块摘要，最后合并为统一摘要。

    - 短文本（<=10000 字符）：一次性摘要
    - 长文本：先逐块摘要，再合并
    """
    content = (text or "").strip()
    if not content:
        return "文档内容为空，无法生成摘要。"

    system_prompt = (
        "你是一个摘要代理。请对输入内容输出：\n"
        "1. 一段简要概述\n"
        "2. 3-7 个关键要点\n"
        "3. 若信息不完整，说明不确定性\n"
    )

    chunks = split_text_for_llm(content, max_chars=10000)

    if len(chunks) == 1:
        user_prompt = f"任务：{task_hint}\n\n内容：\n{chunks[0]}"
        return await chat_once(system_prompt, user_prompt, llm_config)

    # 分块摘要
    partial_summaries: List[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        chunk_prompt = (
            f"任务：{task_hint}\n"
            f"当前处理第 {idx}/{len(chunks)} 部分。\n"
            "请只总结当前部分，并尽量保留关键事实、数字和结论。\n\n"
            f"内容：\n{chunk}"
        )
        partial = await chat_once(system_prompt, chunk_prompt, llm_config)
        partial = partial.strip()
        if partial:
            partial_summaries.append(f"第 {idx} 部分摘要：\n{partial}")

    # 合并
    merged_prompt = (
        f"任务：{task_hint}\n"
        "下面是按顺序得到的分块摘要。请综合它们，输出最终统一摘要，避免重复，"
        "并保留重要事实、数字、约束和不确定性。\n\n"
        + "\n\n".join(partial_summaries)
    )
    return await chat_once(system_prompt, merged_prompt, llm_config)
