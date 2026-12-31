"""互动小游戏生成服务 - 生成HTML5教学互动小游戏"""
import os
import re
import json
import logging
from app.entity import TeachingIntent, GenerationManifest
from app.agents.services.llm_service import use_llm_service
from app.config import settings
from app.agents.core.prompt_loader import load_prompt_section

logger = logging.getLogger(__name__)




def extract_html(raw: str) -> str:
    """从模型回复中取出完整的 HTML 文档，去掉代码块标记和前后的说明文字。"""
    text = raw.strip()
    start = re.search(r"<!doctype\s+html|<html[\s>]", text, re.IGNORECASE)
    if start:
        text = text[start.start():]
    else:
        text = re.sub(r"^```[a-zA-Z]*\s*\n?", "", text)

    end = text.lower().rfind("</html>")
    if end >= 0:
        text = text[:end + len("</html>")]
    else:
        text = re.sub(r"\n?```\s*$", "", text).rstrip() + "\n</html>"
        logger.warning("Game HTML was missing </html> closing tag, appended automatically")

    if not text.lower().startswith("<!doctype"):
        text = "<!DOCTYPE html>\n" + text
    return text


class GameGeneratorService:
    """互动小游戏生成服务"""

    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        game_type: str = "quiz",
        llm_configs: dict | None = None,
    ) -> GenerationManifest:
        """生成HTML5互动小游戏"""
        prompt = load_prompt_section("generators.game").format(
            subject=intent.subject or "通用",
            topic=intent.topic or "知识点复习",
            knowledge_points="、".join(intent.knowledge_points) if intent.knowledge_points else "基础知识",
            game_type=game_type,
        )

        messages = [
            {"role": "system", "content": "你是前端开发专家，只返回HTML代码，不要返回任何解释。"},
            {"role": "user", "content": prompt},
        ]

        async with use_llm_service(llm_configs) as llm:
            html_content = await llm.chat_untruncated(messages, max_tokens=16384, temperature=0.7)

        html_content = extract_html(html_content)

        # 保存文件
        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)

        game_type_names = {
            "quiz": "选择题",
            "matching": "连线配对",
            "sorting": "排序游戏",
            "fillblank": "填空游戏",
        }
        import uuid as _uuid
        unique_id = _uuid.uuid4().hex[:8]
        game_name = game_type_names.get(game_type, game_type)
        output_path = os.path.join(output_dir, f"互动游戏-{game_name}_{unique_id}.html")

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        logger.info(f"互动游戏已生成: {output_path}")
        return GenerationManifest(
            primary=output_path,
            kind="game",
            assets={},
        )


# 全局实例
game_generator_service = GameGeneratorService()
