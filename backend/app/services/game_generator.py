"""互动小游戏生成服务 - 生成HTML5教学互动小游戏"""
import os
import json
import logging
from app.models import TeachingIntent
from app.services.llm_service import llm_service
from app.config import settings

logger = logging.getLogger(__name__)

GAME_PROMPT = """你是一位前端开发专家，擅长制作HTML5教学互动小游戏。

请根据以下教学信息，生成一个完整的、可直接运行的HTML5互动小游戏页面。

【教学信息】
学科: {subject}
主题: {topic}
知识点: {knowledge_points}
游戏类型: {game_type}

【游戏类型说明】
- quiz: 选择题答题游戏（单选/多选）
- matching: 连线配对游戏（拖拽匹配）
- sorting: 排序游戏（拖拽排列正确顺序）
- fillblank: 填空游戏

【要求】
1. 生成一个完整的HTML文件，包含HTML、CSS和JavaScript
2. 界面美观，使用现代扁平化设计风格
3. 使用渐变色背景和圆角卡片
4. 包含计分和反馈机制
5. 至少包含5道题目/配对项，内容必须与知识点紧密相关
6. 支持移动端和PC端的响应式布局
7. 包含开始页面、答题页面和结果页面
8. 动画效果要流畅自然
9. 所有文字使用中文
10. 不依赖任何外部库

请直接返回完整的HTML代码，不要包含任何markdown标记或其他解释文字。
以 <!DOCTYPE html> 开头。
"""


class GameGeneratorService:
    """互动小游戏生成服务"""

    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        game_type: str = "quiz",
    ) -> str:
        """生成HTML5互动小游戏"""
        prompt = GAME_PROMPT.format(
            subject=intent.subject or "通用",
            topic=intent.topic or "知识点复习",
            knowledge_points="、".join(intent.knowledge_points) if intent.knowledge_points else "基础知识",
            game_type=game_type,
        )

        messages = [
            {"role": "system", "content": "你是前端开发专家，只返回HTML代码，不要返回任何解释。"},
            {"role": "user", "content": prompt},
        ]

        html_content = await llm_service.chat(messages, max_tokens=8192, temperature=0.7)

        # 清理可能的markdown标记
        html_content = html_content.strip()
        if html_content.startswith("```html"):
            html_content = html_content[7:]
        if html_content.startswith("```"):
            html_content = html_content[3:]
        if html_content.endswith("```"):
            html_content = html_content[:-3]
        html_content = html_content.strip()

        # 确保以 DOCTYPE 开头
        if not html_content.lower().startswith("<!doctype"):
            html_content = "<!DOCTYPE html>\n" + html_content

        # 保存文件
        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)

        game_type_names = {
            "quiz": "选择题",
            "matching": "连线配对",
            "sorting": "排序游戏",
            "fillblank": "填空游戏",
        }
        game_name = game_type_names.get(game_type, game_type)
        output_path = os.path.join(output_dir, f"互动游戏-{game_name}.html")

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        logger.info(f"互动游戏已生成: {output_path}")
        return output_path


# 全局实例
game_generator_service = GameGeneratorService()
