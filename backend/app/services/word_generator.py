"""Word教案生成服务"""
import os
import logging
import json
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from app.entity import TeachingIntent, LessonPlan
from app.services.llm_service import llm_service
from app.config import settings

logger = logging.getLogger(__name__)

LESSON_PLAN_PROMPT = """你是一位经验丰富的教案设计专家。请根据以下教学需求，编写一份详细的教案文档。

【教学需求】
{intent_json}

【参考资料摘要】
{reference_summary}

【RAG知识库补充】
{rag_context}

请以JSON格式返回教案内容：
{{
    "title": "教案标题",
    "subject": "学科",
    "grade_level": "年级",
    "duration": "课时",
    "teaching_goals": [
        "知识与技能目标：...",
        "过程与方法目标：...",
        "情感态度价值观目标：..."
    ],
    "teaching_focus": "教学重点描述",
    "teaching_difficulty": "教学难点描述",
    "teaching_methods": ["讲授法", "讨论法", "演示法"],
    "teaching_process": [
        {{
            "stage": "导入环节",
            "duration": "5分钟",
            "teacher_activity": "教师活动描述...",
            "student_activity": "学生活动描述...",
            "design_intent": "设计意图说明..."
        }},
        {{
            "stage": "新知讲授",
            "duration": "20分钟",
            "teacher_activity": "...",
            "student_activity": "...",
            "design_intent": "..."
        }},
        {{
            "stage": "巩固练习",
            "duration": "10分钟",
            "teacher_activity": "...",
            "student_activity": "...",
            "design_intent": "..."
        }},
        {{
            "stage": "课堂小结",
            "duration": "5分钟",
            "teacher_activity": "...",
            "student_activity": "...",
            "design_intent": "..."
        }}
    ],
    "classroom_activities": ["活动1描述", "活动2描述"],
    "homework": ["作业1", "作业2"],
    "reflection": "教学反思要点..."
}}

要求：
1. 教学过程至少4个环节，每个环节包含教师活动、学生活动和设计意图
2. 内容详实、可操作性强
3. 体现以学生为中心的教学理念
"""


class WordGeneratorService:
    """Word教案生成服务"""

    async def generate_lesson_plan(
        self,
        intent: TeachingIntent,
        reference_summary: str = "",
        rag_context: str = "",
    ) -> LessonPlan:
        """使用大模型生成教案内容"""
        prompt = LESSON_PLAN_PROMPT.format(
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False, indent=2),
            reference_summary=reference_summary or "无",
            rag_context=rag_context or "无",
        )

        messages = [
            {"role": "system", "content": "你是专业的教案设计专家，只返回JSON格式数据。"},
            {"role": "user", "content": prompt},
        ]
        result = await llm_service.extract_json(messages, temperature=0.5)
        return LessonPlan(**result)

    def _set_cell_shading(self, cell, color_hex: str):
        """设置单元格背景色"""
        shading = cell._element.get_or_add_tcPr()
        shading_elm = shading.makeelement(qn("w:shd"), {
            qn("w:fill"): color_hex,
            qn("w:val"): "clear",
        })
        shading.append(shading_elm)

    def create_docx(self, plan: LessonPlan, output_path: str) -> str:
        """根据教案内容生成DOCX文件"""
        doc = Document()

        # 设置默认字体
        style = doc.styles["Normal"]
        font = style.font
        font.name = "微软雅黑"
        font.size = Pt(11)
        style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

        # ===== 标题 =====
        title = doc.add_heading(plan.title, level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in title.runs:
            run.font.color.rgb = RGBColor(0x22, 0x7C, 0x9D)

        # ===== 基本信息表格 =====
        doc.add_heading("一、基本信息", level=1)
        info_table = doc.add_table(rows=3, cols=4)
        info_table.style = "Table Grid"
        info_table.alignment = WD_TABLE_ALIGNMENT.CENTER

        info_data = [
            ["学  科", plan.subject, "年  级", plan.grade_level],
            ["课  题", plan.title, "课  时", plan.duration],
            ["教学方法", "、".join(plan.teaching_methods), "", ""],
        ]
        for i, row_data in enumerate(info_data):
            for j, cell_text in enumerate(row_data):
                cell = info_table.cell(i, j)
                cell.text = cell_text
                for p in cell.paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in p.runs:
                        run.font.size = Pt(11)
                if j % 2 == 0:  # 标签列
                    self._set_cell_shading(cell, "E8F4F8")
                    for p in cell.paragraphs:
                        for run in p.runs:
                            run.font.bold = True

        # 合并"教学方法"行的后两个单元格
        info_table.cell(2, 1).merge(info_table.cell(2, 3))

        doc.add_paragraph()

        # ===== 教学目标 =====
        doc.add_heading("二、教学目标", level=1)
        for goal in plan.teaching_goals:
            p = doc.add_paragraph(goal, style="List Bullet")
            p.paragraph_format.space_after = Pt(6)

        # ===== 教学重难点 =====
        doc.add_heading("三、教学重难点", level=1)
        p = doc.add_paragraph()
        run = p.add_run("【教学重点】")
        run.font.bold = True
        run.font.color.rgb = RGBColor(0x22, 0x7C, 0x9D)
        p.add_run(f" {plan.teaching_focus}")

        p2 = doc.add_paragraph()
        run2 = p2.add_run("【教学难点】")
        run2.font.bold = True
        run2.font.color.rgb = RGBColor(0xE7, 0x4C, 0x3C)
        p2.add_run(f" {plan.teaching_difficulty}")

        doc.add_paragraph()

        # ===== 教学过程 =====
        doc.add_heading("四、教学过程", level=1)

        if plan.teaching_process:
            # 创建教学过程表格
            proc_table = doc.add_table(rows=1 + len(plan.teaching_process), cols=5)
            proc_table.style = "Table Grid"
            proc_table.alignment = WD_TABLE_ALIGNMENT.CENTER

            # 表头
            headers = ["教学环节", "时间", "教师活动", "学生活动", "设计意图"]
            for j, header in enumerate(headers):
                cell = proc_table.cell(0, j)
                cell.text = header
                self._set_cell_shading(cell, "227C9D")
                for p in cell.paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in p.runs:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        run.font.size = Pt(11)

            # 数据行
            for i, stage in enumerate(plan.teaching_process):
                row_data = [
                    stage.get("stage", ""),
                    stage.get("duration", ""),
                    stage.get("teacher_activity", ""),
                    stage.get("student_activity", ""),
                    stage.get("design_intent", ""),
                ]
                for j, text in enumerate(row_data):
                    cell = proc_table.cell(i + 1, j)
                    cell.text = text
                    for p in cell.paragraphs:
                        for run in p.runs:
                            run.font.size = Pt(10)
                    if i % 2 == 0:
                        self._set_cell_shading(cell, "F8F9FA")

        doc.add_paragraph()

        # ===== 课堂活动 =====
        if plan.classroom_activities:
            doc.add_heading("五、课堂活动设计", level=1)
            for i, activity in enumerate(plan.classroom_activities, 1):
                p = doc.add_paragraph()
                run = p.add_run(f"活动{i}：")
                run.font.bold = True
                p.add_run(activity)

            doc.add_paragraph()

        # ===== 课后作业 =====
        if plan.homework:
            doc.add_heading("六、课后作业", level=1)
            for hw in plan.homework:
                doc.add_paragraph(hw, style="List Number")

            doc.add_paragraph()

        # ===== 教学反思 =====
        if plan.reflection:
            doc.add_heading("七、教学反思", level=1)
            doc.add_paragraph(plan.reflection)

        # 保存
        doc.save(output_path)
        logger.info(f"教案已生成: {output_path}")
        return output_path

    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        reference_summary: str = "",
        rag_context: str = "",
    ) -> str:
        """完整生成流程"""
        plan = await self.generate_lesson_plan(intent, reference_summary, rag_context)

        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"{plan.title}-教案.docx")
        self.create_docx(plan, output_path)

        return output_path


# 全局实例
word_generator_service = WordGeneratorService()
