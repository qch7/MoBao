"""PPT 生成引擎注册表：引擎可用性检查、用户选择的读写与解析、统一的生成入口。

用户在前端「模型配置」里选择引擎（保存在 user_preferences.ppt_engine），未选择时使用服务器的 PPT_ENGINE。
所选引擎在本机不可用时按服务器默认处理；生成失败时回退到 python-pptx，保证总能产出课件。
"""

from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import BASE_DIR, settings
from app.entity import GenerationManifest, TeachingIntent

logger = logging.getLogger(__name__)

ENGINE_AGENT = "agent"
ENGINE_CODEX = "codex"
ENGINE_PYTHON_PPTX = "python-pptx"

ENGINES: dict[str, dict[str, str]] = {
    ENGINE_AGENT: {
        "name": "Agent 引擎（自研）",
        "description": "大模型逐页编写页面，在沙箱中构建、自查布局并经审查员审核，版式丰富，约 5–10 分钟。"
        "需要支持工具调用的文本模型，可在下方「PPT Agent」板块单独配置。",
    },
    ENGINE_CODEX: {
        "name": "Codex 引擎",
        "description": "由 Codex CLI 编写完整的 pptxgenjs 脚本，效果精美但较慢，约 15–20 分钟；"
        "需要服务器安装并登录 Codex CLI。",
    },
    ENGINE_PYTHON_PPTX: {
        "name": "模板快速生成",
        "description": "大模型生成大纲后套用固定模板（python-pptx），约 1 分钟，版式较简单。",
    },
}


def _runtime_dir() -> Path:
    return (BASE_DIR / settings.PPT_RUNTIME_DIR).resolve()


def _node_runtime_problem() -> Optional[str]:
    from app.agents.services.node_sandbox import _node_binary, _node_major_version, node_policy_problem

    if not _node_binary():
        return "服务器未安装 Node.js"
    problem = node_policy_problem(_node_major_version())
    if problem:
        return problem
    if not (_runtime_dir() / "node_modules" / "pptxgenjs").is_dir():
        return f"PPT 运行时依赖未安装（需在 backend/{settings.PPT_RUNTIME_DIR.lstrip('./')} 下执行 npm ci）"
    return None


def engine_status(engine: str) -> tuple[bool, str]:
    """返回 (是否可用, 不可用原因)。"""
    if engine == ENGINE_PYTHON_PPTX:
        return True, ""
    if engine not in ENGINES:
        return False, "未知引擎"
    problem = _node_runtime_problem()
    if problem:
        return False, problem
    if engine == ENGINE_CODEX:
        if not settings.CODEX_ENABLED:
            return False, "服务器未开启 Codex 引擎（CODEX_ENABLED=false）"
        if not shutil.which("codex"):
            return False, "服务器未安装 Codex CLI"
    return True, ""


def default_engine() -> str:
    engine = (settings.PPT_ENGINE or "").strip().lower()
    return engine if engine in ENGINES else ENGINE_AGENT


def list_engines() -> list[dict]:
    default = default_engine()
    rows = []
    for engine_id, info in ENGINES.items():
        available, reason = engine_status(engine_id)
        rows.append({
            "id": engine_id,
            "name": info["name"],
            "description": info["description"],
            "available": available,
            "reason": reason,
            "is_default": engine_id == default,
        })
    return rows


def resolve_engine(choice: Optional[str]) -> str:
    """用户选择 → 服务器默认 → python-pptx，取第一个可用的。"""
    for candidate in (choice, default_engine()):
        if candidate in ENGINES and engine_status(candidate)[0]:
            return candidate
    return ENGINE_PYTHON_PPTX


async def get_user_ppt_engine(db: AsyncSession, user_id: uuid.UUID) -> Optional[str]:
    from app.entity.db import DBUserPreference

    result = await db.execute(select(DBUserPreference.ppt_engine).where(DBUserPreference.user_id == user_id))
    engine = result.scalar_one_or_none()
    return engine if engine in ENGINES else None


async def set_user_ppt_engine(db: AsyncSession, user_id: uuid.UUID, engine: Optional[str]) -> None:
    from app.entity.db import DBUserPreference

    pref = await db.get(DBUserPreference, user_id)
    if pref is None:
        db.add(DBUserPreference(user_id=user_id, ppt_engine=engine))
    else:
        pref.ppt_engine = engine
    await db.flush()


async def generate_ppt(
    engine: str,
    *,
    intent: TeachingIntent,
    session_id: str,
    reference_summary: str = "",
    rag_context: str = "",
    blueprint: Optional[dict] = None,
    enable_web_search: bool = False,
    enable_ai_image: bool = False,
    llm_configs: Optional[dict] = None,
    progress_callback=None,
) -> GenerationManifest:
    """用指定引擎生成 PPT；失败时回退到 python-pptx。产物元数据里记录实际使用的引擎。"""
    from app.agents.services.ppt_generator import ppt_generator_service

    used = engine
    manifest: Optional[GenerationManifest] = None
    fallback_reason = None
    try:
        if engine == ENGINE_AGENT:
            from app.agents.services.agent_ppt_generator import agent_ppt_generator_service

            manifest = await agent_ppt_generator_service.generate(
                intent=intent,
                session_id=session_id,
                reference_summary=reference_summary,
                rag_context=rag_context,
                blueprint=blueprint,
                enable_web_search=enable_web_search,
                enable_ai_image=enable_ai_image,
                llm_configs=llm_configs,
                progress_callback=progress_callback,
            )
        elif engine == ENGINE_CODEX:
            from app.agents.services.codex_ppt_generator import codex_ppt_generator_service

            manifest = await codex_ppt_generator_service.generate(
                intent=intent,
                session_id=session_id,
                reference_summary=reference_summary,
                rag_context=rag_context,
                blueprint=blueprint,
                enable_web_search=enable_web_search,
                enable_ai_image=enable_ai_image,
                progress_callback=progress_callback,
                llm_configs=llm_configs,
            )
    except Exception as exc:
        fallback_reason = str(exc)[:500] or "所选引擎生成失败"
        logger.warning("%s PPT 生成失败，回退到 python-pptx: %s", ENGINES[engine]["name"], exc)

    if manifest is None:
        used = ENGINE_PYTHON_PPTX
        if progress_callback:
            await progress_callback("正在使用模板引擎生成 PPT")
        manifest = await ppt_generator_service.generate(
            intent, session_id, reference_summary=reference_summary, rag_context=rag_context,
            llm_configs=llm_configs,
        )

    metadata = dict(manifest.metadata or {})
    metadata["engine"] = used
    if used != engine:
        metadata["fallback_from"] = engine
        metadata["fallback_reason"] = fallback_reason
    manifest.metadata = metadata
    logger.info("PPT 生成完成 | 请求引擎=%s | 实际引擎=%s | %s", engine, used, manifest.primary)
    return manifest
