"""Word教案生成服务"""
import os
import logging
import json
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from app.entity import TeachingIntent, LessonPlan, GenerationManifest
from app.agents.services.llm_service import use_llm_service
from app.config import settings
from app.agents.services.filename_utils import sanitize_filename
from app.agents.core.prompt_loader import load_prompt_section

logger = logging.getLogger(__name__)




class WordGeneratorService:
    """Word教案生成服务"""

    async def generate_lesson_plan(
        self,
        intent: TeachingIntent,
        reference_summary: str = "",
        rag_context: str = "",
        llm_configs: dict | None = None,
    ) -> LessonPlan:
        """使用大模型生成教案内容"""
        prompt = load_prompt_section("generators.word_lesson").format(
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False, indent=2),
            reference_summary=reference_summary or "无",
            rag_context=rag_context or "无",
        )

        messages = [
            {"role": "system", "content": "你是专业的教案设计专家，只返回JSON格式数据。"},
            {"role": "user", "content": prompt},
        ]
        async with use_llm_service(llm_configs) as llm:
            result = await llm.extract_json(messages, temperature=0.5)
        return LessonPlan(**result)

    async def generate_edit(
        self,
        session_id: str,
        original_metadata_json: dict,
        user_prompt: str,
        llm_configs: dict | None = None,
    ) -> GenerationManifest:
        """对已有的教案结构进行局部修改"""
        prompt = (
            "你是一个专业的教案编辑专家。\n"
            "以下是当前教案的 JSON 数据结构内容：\n"
            f"```json\n{json.dumps(original_metadata_json, ensure_ascii=False, indent=2)}\n```\n\n"
            f"用户的修改要求是：\n{user_prompt}\n\n"
            "请基于用户的要求对上述教案数据进行修改，并返回完整的新教案 JSON 结构。"
            "注意：只返回修改后的完整 JSON 数据，不要包含任何额外的对话内容或注释。保持和原来一致的字段结构。"
        )

        messages = [
            {"role": "system", "content": "你是专业的教案编辑引擎，严格且仅输出符合 LessonPlan schema 的 JSON。"},
            {"role": "user", "content": prompt},
        ]
        async with use_llm_service(llm_configs) as llm:
            result = await llm.extract_json(messages, temperature=0.5)
        new_plan = LessonPlan(**result)

        import uuid
        unique_id = uuid.uuid4().hex[:8]
        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        safe_title = sanitize_filename(new_plan.title)
        output_path = os.path.join(output_dir, f"edited_{unique_id}_{safe_title}-教案.docx")

        self.create_docx(new_plan, output_path)

        return GenerationManifest(
            primary=output_path,
            kind="word",
            assets={},
            metadata=new_plan.model_dump(),
        )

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
        llm_configs: dict | None = None,
    ) -> GenerationManifest:
        """完整生成流程

        Returns:
            GenerationManifest with the DOCX as primary and lesson plan as metadata.
        """
        plan = await self.generate_lesson_plan(intent, reference_summary, rag_context, llm_configs)

        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        import uuid as _uuid
        unique_id = _uuid.uuid4().hex[:8]
        safe_title = sanitize_filename(plan.title)
        output_path = os.path.join(output_dir, f"{safe_title}_{unique_id}-教案.docx")
        self.create_docx(plan, output_path)

        return GenerationManifest(
            primary=output_path,
            kind="word",
            assets={},
            metadata=plan.model_dump(),
        )


# 全局实例
word_generator_service = WordGeneratorService()
