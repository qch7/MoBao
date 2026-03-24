"""PPT课件生成服务"""
import os
import logging
from typing import Optional
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from app.entity import TeachingIntent, PptOutline, SlideContent
from app.services.llm_service import llm_service
from app.config import settings

logger = logging.getLogger(__name__)

# 主题颜色方案
THEME = {
    "primary": RGBColor(0x22, 0x7C, 0x9D),       # 深青色
    "secondary": RGBColor(0x17, 0xA2, 0xB8),      # 蓝绿色
    "accent": RGBColor(0xFF, 0xB7, 0x03),          # 金色
    "bg_dark": RGBColor(0x1A, 0x1A, 0x2E),         # 深色背景
    "bg_light": RGBColor(0xF8, 0xF9, 0xFA),        # 浅色背景
    "text_dark": RGBColor(0x2D, 0x3A, 0x4A),       # 深色文字
    "text_light": RGBColor(0xFF, 0xFF, 0xFF),       # 白色文字
    "text_muted": RGBColor(0x6C, 0x75, 0x7D),      # 灰色文字
}

OUTLINE_PROMPT = """你是一位专业的教学课件设计师。请根据以下教学需求，设计一份完整的PPT课件大纲。

【教学需求】
{intent_json}

【参考资料摘要】
{reference_summary}

【RAG知识库补充】
{rag_context}

请以JSON格式返回PPT大纲，格式如下：
{{
    "title": "课件标题",
    "subtitle": "副标题（如课程名称-主题）",
    "author": "教师",
    "slides": [
        {{
            "slide_number": 1,
            "layout": "title",
            "title": "封面标题",
            "content": ["副标题内容"],
            "notes": "演讲备注"
        }},
        {{
            "slide_number": 2,
            "layout": "content",
            "title": "目录",
            "content": ["1. 知识点一", "2. 知识点二", "3. 知识点三"],
            "notes": ""
        }},
        {{
            "slide_number": 3,
            "layout": "section",
            "title": "第一部分：知识点标题",
            "content": ["本节要点概述"],
            "notes": ""
        }},
        {{
            "slide_number": 4,
            "layout": "content",
            "title": "具体知识点",
            "content": ["要点1：详细说明", "要点2：详细说明", "要点3：详细说明"],
            "notes": "教学补充说明"
        }},
        {{
            "slide_number": 5,
            "layout": "two_column",
            "title": "对比/分类标题",
            "content": ["左列内容1|右列内容1", "左列内容2|右列内容2"],
            "notes": ""
        }},
        {{
            "slide_number": -1,
            "layout": "summary",
            "title": "课堂总结",
            "content": ["总结要点1", "总结要点2", "总结要点3"],
            "notes": "总结展望"
        }}
    ]
}}

要求：
1. 内容全面覆盖所有知识点，逻辑结构清晰
2. 每页内容要点3-5条，每条简洁明了
3. 包含：封面(title) → 目录(content) → 章节页(section) → 内容页(content/two_column) → 总结页(summary)
4. 总页数10-20页为宜
5. notes中可写教师讲解要点
"""


class PptGeneratorService:
    """PPT课件生成服务"""

    async def generate_outline(
        self,
        intent: TeachingIntent,
        reference_summary: str = "",
        rag_context: str = "",
    ) -> PptOutline:
        """使用大模型生成PPT大纲"""
        import json
        prompt = OUTLINE_PROMPT.format(
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False, indent=2),
            reference_summary=reference_summary or "无",
            rag_context=rag_context or "无",
        )

        messages = [
            {"role": "system", "content": "你是专业的教学课件设计师，只返回JSON格式数据。"},
            {"role": "user", "content": prompt},
        ]
        result = await llm_service.extract_json(messages, temperature=0.5)
        return PptOutline(**result)

    def create_pptx(self, outline: PptOutline, output_path: str) -> str:
        """根据大纲生成PPTX文件"""
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        for slide_data in outline.slides:
            layout_name = slide_data.layout.lower()
            if layout_name == "title":
                self._add_title_slide(prs, outline, slide_data)
            elif layout_name == "section":
                self._add_section_slide(prs, slide_data)
            elif layout_name == "two_column":
                self._add_two_column_slide(prs, slide_data)
            elif layout_name == "summary":
                self._add_summary_slide(prs, slide_data)
            else:
                self._add_content_slide(prs, slide_data)

        prs.save(output_path)
        logger.info(f"PPT已生成: {output_path}")
        return output_path

    def _add_title_slide(self, prs: Presentation, outline: PptOutline, slide_data: SlideContent):
        """封面页"""
        slide = prs.slides.add_slide(prs.slide_layouts[6])  # 空白布局

        # 背景
        bg = slide.background
        fill = bg.fill
        fill.gradient()
        fill.gradient_stops[0].color.rgb = THEME["bg_dark"]
        fill.gradient_stops[0].position = 0.0
        fill.gradient_stops[1].color.rgb = THEME["primary"]
        fill.gradient_stops[1].position = 1.0

        # 装饰线
        line = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(1), Inches(2.8),
            Inches(2), Pt(4)
        )
        line.fill.solid()
        line.fill.fore_color.rgb = THEME["accent"]
        line.line.fill.background()

        # 标题
        title_box = slide.shapes.add_textbox(Inches(1), Inches(3.0), Inches(11), Inches(1.5))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = outline.title
        p.font.size = Pt(44)
        p.font.bold = True
        p.font.color.rgb = THEME["text_light"]

        # 副标题
        if outline.subtitle:
            sub_box = slide.shapes.add_textbox(Inches(1), Inches(4.6), Inches(11), Inches(1))
            tf2 = sub_box.text_frame
            p2 = tf2.paragraphs[0]
            p2.text = outline.subtitle
            p2.font.size = Pt(22)
            p2.font.color.rgb = THEME["accent"]

        # 备注
        if slide_data.notes:
            slide.notes_slide.notes_text_frame.text = slide_data.notes

    def _add_section_slide(self, prs: Presentation, slide_data: SlideContent):
        """章节过渡页"""
        slide = prs.slides.add_slide(prs.slide_layouts[6])

        # 背景
        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = THEME["primary"]

        # 装饰圆
        circle = slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            Inches(9), Inches(-1),
            Inches(6), Inches(6)
        )
        circle.fill.solid()
        circle.fill.fore_color.rgb = THEME["secondary"]
        circle.fill.fore_color.brightness = 0.2
        circle.line.fill.background()

        # 标题
        title_box = slide.shapes.add_textbox(Inches(1), Inches(2.5), Inches(8), Inches(2))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = slide_data.title
        p.font.size = Pt(40)
        p.font.bold = True
        p.font.color.rgb = THEME["text_light"]

        # 描述
        if slide_data.content:
            desc_box = slide.shapes.add_textbox(Inches(1), Inches(4.5), Inches(8), Inches(1.5))
            tf2 = desc_box.text_frame
            tf2.word_wrap = True
            for line in slide_data.content:
                p2 = tf2.add_paragraph() if tf2.paragraphs[0].text else tf2.paragraphs[0]
                p2.text = line
                p2.font.size = Pt(20)
                p2.font.color.rgb = THEME["text_light"]
                p2.font.color.brightness = 0.3

        if slide_data.notes:
            slide.notes_slide.notes_text_frame.text = slide_data.notes

    def _add_content_slide(self, prs: Presentation, slide_data: SlideContent):
        """内容页"""
        slide = prs.slides.add_slide(prs.slide_layouts[6])

        # 浅色背景
        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = THEME["bg_light"]

        # 顶部装饰条
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(0), Inches(0),
            prs.slide_width, Inches(0.08)
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = THEME["primary"]
        bar.line.fill.background()

        # 标题
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.5), Inches(0.9))
        tf = title_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = slide_data.title
        p.font.size = Pt(30)
        p.font.bold = True
        p.font.color.rgb = THEME["text_dark"]

        # 标题下划线
        underline = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(0.8), Inches(1.3),
            Inches(1.5), Pt(3)
        )
        underline.fill.solid()
        underline.fill.fore_color.rgb = THEME["accent"]
        underline.line.fill.background()

        # 内容区域
        if slide_data.content:
            content_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), Inches(11.5), Inches(5.2))
            tf2 = content_box.text_frame
            tf2.word_wrap = True

            for i, item in enumerate(slide_data.content):
                p2 = tf2.add_paragraph() if i > 0 else tf2.paragraphs[0]
                p2.text = f"  •  {item}"
                p2.font.size = Pt(20)
                p2.font.color.rgb = THEME["text_dark"]
                p2.space_after = Pt(14)
                p2.line_spacing = 1.5

        if slide_data.notes:
            slide.notes_slide.notes_text_frame.text = slide_data.notes

    def _add_two_column_slide(self, prs: Presentation, slide_data: SlideContent):
        """两栏对比页"""
        slide = prs.slides.add_slide(prs.slide_layouts[6])

        bg = slide.background
        fill = bg.fill
        fill.solid()
        fill.fore_color.rgb = THEME["bg_light"]

        # 顶部装饰条
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(0), Inches(0),
            prs.slide_width, Inches(0.08)
        )
        bar.fill.solid()
        bar.fill.fore_color.rgb = THEME["primary"]
        bar.line.fill.background()

        # 标题
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.5), Inches(0.9))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = slide_data.title
        p.font.size = Pt(30)
        p.font.bold = True
        p.font.color.rgb = THEME["text_dark"]

        # 左右两栏
        left_items = []
        right_items = []
        for item in slide_data.content:
            if "|" in item:
                parts = item.split("|", 1)
                left_items.append(parts[0].strip())
                right_items.append(parts[1].strip())
            else:
                left_items.append(item)

        # 左栏
        left_box = slide.shapes.add_textbox(Inches(0.8), Inches(1.8), Inches(5.5), Inches(5))
        tf_l = left_box.text_frame
        tf_l.word_wrap = True
        for i, item in enumerate(left_items):
            p = tf_l.add_paragraph() if i > 0 else tf_l.paragraphs[0]
            p.text = f"  •  {item}"
            p.font.size = Pt(18)
            p.font.color.rgb = THEME["text_dark"]
            p.space_after = Pt(10)

        # 右栏
        if right_items:
            right_box = slide.shapes.add_textbox(Inches(7), Inches(1.8), Inches(5.5), Inches(5))
            tf_r = right_box.text_frame
            tf_r.word_wrap = True
            for i, item in enumerate(right_items):
                p = tf_r.add_paragraph() if i > 0 else tf_r.paragraphs[0]
                p.text = f"  •  {item}"
                p.font.size = Pt(18)
                p.font.color.rgb = THEME["text_dark"]
                p.space_after = Pt(10)

        if slide_data.notes:
            slide.notes_slide.notes_text_frame.text = slide_data.notes

    def _add_summary_slide(self, prs: Presentation, slide_data: SlideContent):
        """总结页"""
        slide = prs.slides.add_slide(prs.slide_layouts[6])

        # 背景
        bg = slide.background
        fill = bg.fill
        fill.gradient()
        fill.gradient_stops[0].color.rgb = THEME["primary"]
        fill.gradient_stops[0].position = 0.0
        fill.gradient_stops[1].color.rgb = THEME["bg_dark"]
        fill.gradient_stops[1].position = 1.0

        # 标题
        title_box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(11), Inches(1.5))
        tf = title_box.text_frame
        p = tf.paragraphs[0]
        p.text = slide_data.title
        p.font.size = Pt(36)
        p.font.bold = True
        p.font.color.rgb = THEME["text_light"]
        p.alignment = PP_ALIGN.CENTER

        # 总结要点
        if slide_data.content:
            content_box = slide.shapes.add_textbox(Inches(2), Inches(2.8), Inches(9), Inches(4))
            tf2 = content_box.text_frame
            tf2.word_wrap = True
            for i, item in enumerate(slide_data.content):
                p2 = tf2.add_paragraph() if i > 0 else tf2.paragraphs[0]
                p2.text = f"✓  {item}"
                p2.font.size = Pt(22)
                p2.font.color.rgb = THEME["text_light"]
                p2.space_after = Pt(16)

        # 感谢语
        thanks_box = slide.shapes.add_textbox(Inches(1), Inches(6.2), Inches(11), Inches(0.8))
        tf3 = thanks_box.text_frame
        p3 = tf3.paragraphs[0]
        p3.text = "感谢聆听"
        p3.font.size = Pt(28)
        p3.font.color.rgb = THEME["accent"]
        p3.alignment = PP_ALIGN.CENTER

        if slide_data.notes:
            slide.notes_slide.notes_text_frame.text = slide_data.notes

    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        reference_summary: str = "",
        rag_context: str = "",
    ) -> str:
        """完整生成流程：生成大纲 → 创建PPTX"""
        # 1. 生成大纲
        outline = await self.generate_outline(intent, reference_summary, rag_context)

        # 2. 创建PPTX
        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"{outline.title}.pptx")
        self.create_pptx(outline, output_path)

        return output_path


# 全局实例
ppt_generator_service = PptGeneratorService()
