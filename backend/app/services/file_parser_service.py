"""多模态文件解析服务 - PDF/Word/PPT/图片/视频解析"""
import os
import logging
from typing import Optional
from app.models import FileType, UploadedFile
from app.config import settings

logger = logging.getLogger(__name__)


class FileParserService:
    """多模态文件解析服务"""

    def detect_file_type(self, filename: str) -> FileType:
        """根据文件扩展名检测文件类型"""
        ext = os.path.splitext(filename)[1].lower()
        type_map = {
            ".pdf": FileType.PDF,
            ".doc": FileType.WORD,
            ".docx": FileType.WORD,
            ".ppt": FileType.PPT,
            ".pptx": FileType.PPT,
            ".txt": FileType.TEXT,
            ".md": FileType.TEXT,
            ".csv": FileType.TEXT,
            ".json": FileType.TEXT,
            ".xml": FileType.TEXT,
            ".jpg": FileType.IMAGE,
            ".jpeg": FileType.IMAGE,
            ".png": FileType.IMAGE,
            ".gif": FileType.IMAGE,
            ".bmp": FileType.IMAGE,
            ".mp4": FileType.VIDEO,
            ".avi": FileType.VIDEO,
            ".mov": FileType.VIDEO,
            ".mkv": FileType.VIDEO,
            ".webm": FileType.VIDEO,
        }
        return type_map.get(ext, FileType.OTHER)

    async def parse_file(self, file_path: str, file_type: FileType) -> str:
        """解析文件，提取文本内容"""
        parsers = {
            FileType.PDF: self._parse_pdf,
            FileType.WORD: self._parse_word,
            FileType.PPT: self._parse_ppt,
            FileType.TEXT: self._parse_text,
            FileType.IMAGE: self._parse_image,
            FileType.VIDEO: self._parse_video,
        }
        parser = parsers.get(file_type)
        if parser:
            return await parser(file_path)
        return f"[不支持的文件类型: {file_type}]"

    async def _parse_text(self, file_path: str) -> str:
        """解析纯文本文件（txt/md/csv/json/xml）"""
        try:
            for encoding in ["utf-8", "gbk", "gb2312", "latin-1"]:
                try:
                    with open(file_path, "r", encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            return "[文本文件编码无法识别]"
        except Exception as e:
            logger.error(f"文本文件解析失败: {e}")
            return f"[文本解析失败: {str(e)}]"

    async def _parse_pdf(self, file_path: str) -> str:
        """解析PDF文件"""
        try:
            import pdfplumber
            text_parts = []
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"[第{i+1}页]\n{page_text}")

                    # 提取表格
                    tables = page.extract_tables()
                    for j, table in enumerate(tables):
                        table_text = "\n".join(
                            [" | ".join([cell or "" for cell in row]) for row in table]
                        )
                        text_parts.append(f"[第{i+1}页-表格{j+1}]\n{table_text}")

            return "\n\n".join(text_parts)
        except Exception as e:
            logger.error(f"PDF解析失败: {e}")
            # 降级使用 PyMuPDF
            try:
                import fitz
                doc = fitz.open(file_path)
                text = "\n\n".join([page.get_text() for page in doc])
                doc.close()
                return text
            except Exception as e2:
                logger.error(f"PDF降级解析也失败: {e2}")
                return f"[PDF解析失败: {str(e)}]"

    async def _parse_word(self, file_path: str) -> str:
        """解析Word文档"""
        try:
            from docx import Document
            doc = Document(file_path)
            parts = []

            for para in doc.paragraphs:
                if para.text.strip():
                    style_name = para.style.name if para.style else ""
                    if "Heading" in style_name:
                        level = style_name.replace("Heading ", "").strip()
                        parts.append(f"{'#' * int(level if level.isdigit() else 1)} {para.text}")
                    else:
                        parts.append(para.text)

            # 提取表格
            for i, table in enumerate(doc.tables):
                rows = []
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    rows.append(" | ".join(cells))
                parts.append(f"[表格{i+1}]\n" + "\n".join(rows))

            return "\n\n".join(parts)
        except Exception as e:
            logger.error(f"Word解析失败: {e}")
            return f"[Word解析失败: {str(e)}]"

    async def _parse_ppt(self, file_path: str) -> str:
        """解析PPT文件"""
        try:
            from pptx import Presentation
            prs = Presentation(file_path)
            parts = []

            for i, slide in enumerate(prs.slides):
                slide_texts = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                slide_texts.append(para.text)
                if slide_texts:
                    parts.append(f"[幻灯片{i+1}]\n" + "\n".join(slide_texts))

            return "\n\n".join(parts)
        except Exception as e:
            logger.error(f"PPT解析失败: {e}")
            return f"[PPT解析失败: {str(e)}]"

    async def _parse_image(self, file_path: str) -> str:
        """解析图片 - 返回图片描述（需要多模态模型）"""
        try:
            import base64
            from app.services.llm_service import llm_service

            with open(file_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode()

            ext = os.path.splitext(file_path)[1].lower().replace(".", "")
            mime_type = f"image/{ext}" if ext != "jpg" else "image/jpeg"

            # 使用多模态大模型分析图片
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "请详细描述这张图片的内容，如果包含文字请提取出来。如果是教学相关的图片，请分析其中的知识点。"},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_data}"}},
                    ],
                }
            ]
            result = await llm_service.chat(messages)
            return f"[图片分析]\n{result}"
        except Exception as e:
            logger.error(f"图片解析失败: {e}")
            return f"[图片文件: {os.path.basename(file_path)}]"

    async def _parse_video(self, file_path: str) -> str:
        """解析视频 - 提取关键帧并分析"""
        try:
            import subprocess
            import base64
            import tempfile

            # 使用ffmpeg提取关键帧（每30秒一帧）
            with tempfile.TemporaryDirectory() as tmpdir:
                output_pattern = os.path.join(tmpdir, "frame_%04d.jpg")
                cmd = [
                    "ffmpeg", "-i", file_path,
                    "-vf", "fps=1/30,scale=640:-1",
                    "-q:v", "3",
                    "-frames:v", "10",
                    output_pattern,
                    "-y", "-loglevel", "quiet"
                ]
                subprocess.run(cmd, timeout=60)

                # 获取提取的帧文件
                frames = sorted([
                    os.path.join(tmpdir, f) for f in os.listdir(tmpdir)
                    if f.endswith(".jpg")
                ])

                if not frames:
                    return "[视频关键帧提取失败]"

                # 分析前几帧
                descriptions = []
                for i, frame_path in enumerate(frames[:5]):
                    desc = await self._parse_image(frame_path)
                    descriptions.append(f"[关键帧{i+1}] {desc}")

                return "\n\n".join(descriptions)
        except FileNotFoundError:
            logger.warning("ffmpeg 未安装，无法处理视频")
            return "[视频处理需要安装ffmpeg]"
        except Exception as e:
            logger.error(f"视频解析失败: {e}")
            return f"[视频解析失败: {str(e)}]"


# 全局实例
file_parser_service = FileParserService()
