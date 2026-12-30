"""课件产物登记表：新增一种产物时，只需在这里登记它的名称、生成函数和（可选的）修改函数。"""
import os
import uuid
from dataclasses import dataclass
from typing import Awaitable, Callable

from sqlalchemy import select

from app.agents.services.editor_ppt_generator import editor_ppt_generator_service
from app.agents.services.game_generator import game_generator_service
from app.agents.services.ppt_engines import generate_ppt
from app.agents.services.word_generator import word_generator_service
from app.entity import GenerateRequest, GenerationManifest, TeachingIntent
from app.entity.db import DBOutputedFile


class EditSourceMissing(LookupError):
    """找不到修改所依据的原始内容。"""


@dataclass(frozen=True)
class Artifact:
    label: str
    generate: Callable[[GenerateRequest, TeachingIntent, dict], Awaitable[GenerationManifest]]
    # 读取修改依据；返回值原样传给 edit(session_id, source, instruction, llm_configs)
    load_edit_source: Callable[[object, DBOutputedFile], Awaitable[object]] | None = None
    edit: Callable[..., Awaitable[GenerationManifest]] | None = None


async def _generate_ppt(request, intent, context):
    return await generate_ppt(
        context["engine"], intent=intent, session_id=str(request.session_id),
        reference_summary=context["reference_summary"], rag_context=context["rag_context"],
        blueprint=context["blueprint"], llm_configs=context["llm_configs"],
        enable_web_search=request.enable_web_search, enable_ai_image=request.enable_ai_image,
        progress_callback=context.get("progress_callback"),
    )


async def _generate_word(request, intent, context):
    return await word_generator_service.generate(
        intent=intent, session_id=str(request.session_id),
        reference_summary=context["reference_summary"], rag_context=context["rag_context"],
        llm_configs=context["llm_configs"],
    )


async def _generate_game(request, intent, context):
    return await game_generator_service.generate(
        intent, str(request.session_id), request.game_type, llm_configs=context["llm_configs"],
    )


async def _ppt_script_path(db, file: DBOutputedFile) -> str:
    scripts = select(DBOutputedFile.file_path).where(
        DBOutputedFile.session_id == file.session_id, DBOutputedFile.kind == "script",
    )
    path = await db.scalar(scripts.where(DBOutputedFile.primary_file_id == file.id).limit(1))
    if path is None:
        # 早期数据没有记录脚本属于哪个 PPT，只能取最新的未关联脚本
        path = await db.scalar(
            scripts.where(DBOutputedFile.primary_file_id.is_(None))
            .order_by(DBOutputedFile.created_at.desc()).limit(1)
        )
    if path is None:
        raise EditSourceMissing("这一版 PPT 没有可修改的脚本，请重新生成后再修改")
    if not os.path.exists(path):
        raise EditSourceMissing("PPT 脚本文件已丢失，请重新生成后再修改")
    return path


async def _word_outline(db, file: DBOutputedFile) -> dict:
    if not file.metadata_json:
        raise EditSourceMissing("这一版教案没有大纲数据，请重新生成后再修改")
    return file.metadata_json


async def _edit_ppt(session_id: uuid.UUID, source, instruction, llm_configs):
    return await editor_ppt_generator_service.generate_edit(
        session_id=str(session_id), original_js_path=source, user_prompt=instruction, llm_configs=llm_configs,
    )


async def _edit_word(session_id: uuid.UUID, source, instruction, llm_configs):
    return await word_generator_service.generate_edit(
        session_id=str(session_id), original_metadata_json=source, user_prompt=instruction, llm_configs=llm_configs,
    )


ARTIFACTS: dict[str, Artifact] = {
    "ppt": Artifact("PPT 课件", _generate_ppt, _ppt_script_path, _edit_ppt),
    "word": Artifact("Word 教案", _generate_word, _word_outline, _edit_word),
    "game": Artifact("互动游戏", _generate_game),
}
