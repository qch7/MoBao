"""Multimodal file parsing service: PDF/Word/PPT/Text/Image/Video."""
import asyncio
import os
import logging
from typing import Any, Optional

from app.agents.core.openai_client import create_openai_client
from app.config import settings
from app.entity import FileType

logger = logging.getLogger(__name__)


def _looks_like_image_generation_model(model_name: str) -> bool:
    lowered = (model_name or "").lower()
    return any(token in lowered for token in ("wanx", "flux", "sdxl", "stable-diffusion"))


def _looks_like_multimodal_chat_model(model_name: str) -> bool:
    lowered = (model_name or "").lower()
    return any(
        token in lowered
        for token in (
            "gpt-4o",
            "gpt-4.1",
            "qwen-vl",
            "vl-",
            "vision",
            "glm-4.1v",
            "glm-4v",
            "qwen3.5",
            "qwen-plus",
            "qwen-max",
        )
    )


class FileParserService:
    """Parse uploaded files into text or multimodal summaries."""

    _TEXT_FALLBACK_KEYS = ["interviewer", "default", "architect", "supervisor"]

    def detect_file_type(self, filename: str) -> FileType:
        ext = os.path.splitext(filename)[1].lower()
        type_map = {
            ".pdf": FileType.PDF,
            ".doc": FileType.WORD,
            ".docx": FileType.WORD,
            ".ppt": FileType.PPT,
            ".pptx": FileType.PPT,
            ".txt": FileType.TEXT,
            ".md": FileType.TEXT,
            ".markdown": FileType.TEXT,
            ".html": FileType.TEXT,
            ".htm": FileType.TEXT,
            ".css": FileType.TEXT,
            ".js": FileType.TEXT,
            ".ts": FileType.TEXT,
            ".jsx": FileType.TEXT,
            ".tsx": FileType.TEXT,
            ".csv": FileType.TEXT,
            ".json": FileType.TEXT,
            ".xml": FileType.TEXT,
            ".yaml": FileType.TEXT,
            ".yml": FileType.TEXT,
            ".ini": FileType.TEXT,
            ".conf": FileType.TEXT,
            ".log": FileType.TEXT,
            ".sql": FileType.TEXT,
            ".py": FileType.TEXT,
            ".java": FileType.TEXT,
            ".c": FileType.TEXT,
            ".cpp": FileType.TEXT,
            ".h": FileType.TEXT,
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
            ".mp3": FileType.AUDIO,
            ".wav": FileType.AUDIO,
            ".m4a": FileType.AUDIO,
            ".aac": FileType.AUDIO,
            ".flac": FileType.AUDIO,
            ".ogg": FileType.AUDIO,
        }
        return type_map.get(ext, FileType.OTHER)

    def _preferred_multimodal_keys(self, file_type: FileType) -> list[str]:
        if file_type == FileType.VIDEO:
            return [
                "multimodal_parser:video",
                "multimodal_parser:vision",
                "multimodal_parser:image",
                "default:video",
                "default:vision",
                "default:image",
            ]
        if file_type == FileType.AUDIO:
            return ["multimodal_parser:audio", "default:audio"]
        return ["multimodal_parser:vision", "multimodal_parser:image", "default:vision", "default:image"]

    def choose_parser_llm_config(
        self,
        file_type: FileType,
        llm_configs: Optional[dict[str, dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        llm_configs = llm_configs or {}

        preferred_keys = self._preferred_multimodal_keys(file_type) + self._TEXT_FALLBACK_KEYS
        for key in preferred_keys:
            cfg = llm_configs.get(key)
            if not cfg:
                continue
            model_name = cfg.get("model", "")
            if _looks_like_image_generation_model(model_name):
                logger.info(
                    "Multimodal parser skipped config | key=%s | model=%s | reason=image_generation_model",
                    key,
                    model_name,
                )
                continue
            if _looks_like_multimodal_chat_model(model_name):
                logger.info(
                    "Multimodal parser selected user config | file_type=%s | key=%s | provider=%s | model=%s | base_url=%s",
                    file_type.value,
                    key,
                    cfg.get("provider", ""),
                    model_name,
                    cfg.get("base_url", ""),
                )
                return cfg

        fallback = {
            "provider": settings.LLM_PROVIDER,
            "model": settings.LLM_MODEL,
            "api_key": settings.LLM_API_KEY,
            "base_url": settings.LLM_BASE_URL,
        }
        logger.info(
            "Multimodal parser falling back to global config | file_type=%s | provider=%s | model=%s | base_url=%s",
            file_type.value,
            fallback["provider"],
            fallback["model"],
            fallback["base_url"],
        )
        return fallback

    async def parse_file(
        self,
        file_path: str,
        file_type: FileType,
        llm_config: Optional[dict[str, Any]] = None,
        llm_configs: Optional[dict[str, dict[str, Any]]] = None,
    ) -> str:
        # 文档解析是同步的 CPU/IO 密集操作，放到线程池执行，避免阻塞事件循环
        sync_parsers = {
            FileType.PDF: self._parse_pdf,
            FileType.WORD: self._parse_word,
            FileType.PPT: self._parse_ppt,
            FileType.TEXT: self._parse_text,
        }
        async_parsers = {
            FileType.IMAGE: self._parse_image,
            FileType.VIDEO: self._parse_video,
        }
        if file_type in sync_parsers:
            return await asyncio.to_thread(sync_parsers[file_type], file_path)
        if file_type in async_parsers:
            return await async_parsers[file_type](file_path, llm_config=llm_config, llm_configs=llm_configs)
        return f"[Unsupported file type: {file_type}]"

    def _parse_text(self, file_path: str, **_: Any) -> str:
        try:
            for encoding in ["utf-8", "gbk", "gb2312", "latin-1"]:
                try:
                    with open(file_path, "r", encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            return "[Text encoding could not be recognized]"
        except Exception as e:
            logger.error("Text parsing failed: %s", e)
            return f"[Text parsing failed: {e}]"

    def _parse_pdf(self, file_path: str, **_: Any) -> str:
        try:
            import pdfplumber

            text_parts = []
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"[Page {i + 1}]\n{page_text}")
                    tables = page.extract_tables()
                    for j, table in enumerate(tables):
                        table_text = "\n".join([" | ".join([cell or "" for cell in row]) for row in table])
                        text_parts.append(f"[Page {i + 1} Table {j + 1}]\n{table_text}")
            return "\n\n".join(text_parts)
        except Exception as e:
            logger.error("PDF parsing failed: %s", e)
            try:
                import fitz

                doc = fitz.open(file_path)
                text = "\n\n".join([page.get_text() for page in doc])
                doc.close()
                return text
            except Exception as e2:
                logger.error("PDF fallback parsing failed: %s", e2)
                return f"[PDF parsing failed: {e}]"

    def _parse_word(self, file_path: str, **_: Any) -> str:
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
            for i, table in enumerate(doc.tables):
                rows = []
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    rows.append(" | ".join(cells))
                parts.append(f"[Table {i + 1}]\n" + "\n".join(rows))
            return "\n\n".join(parts)
        except Exception as e:
            logger.error("Word parsing failed: %s", e)
            return f"[Word parsing failed: {e}]"

    def _parse_ppt(self, file_path: str, **_: Any) -> str:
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
                    parts.append(f"[Slide {i + 1}]\n" + "\n".join(slide_texts))
            return "\n\n".join(parts)
        except Exception as e:
            logger.error("PPT parsing failed: %s", e)
            return f"[PPT parsing failed: {e}]"

    async def _parse_image(
        self,
        file_path: str,
        llm_config: Optional[dict[str, Any]] = None,
        llm_configs: Optional[dict[str, dict[str, Any]]] = None,
        **_: Any,
    ) -> str:
        try:
            import base64

            selected_config = llm_config or self.choose_parser_llm_config(FileType.IMAGE, llm_configs)
            with open(file_path, "rb") as f:
                raw_bytes = f.read()
                image_data = base64.b64encode(raw_bytes).decode()

            ext = os.path.splitext(file_path)[1].lower().replace(".", "")
            mime_type = f"image/{ext}" if ext != "jpg" else "image/jpeg"
            model_name = selected_config.get("model", settings.LLM_MODEL)
            provider = selected_config.get("provider", settings.LLM_PROVIDER)
            base_url = selected_config.get("base_url", settings.LLM_BASE_URL)
            api_key = selected_config.get("api_key", settings.LLM_API_KEY)

            logger.info(
                "Image parsing request prepared | file=%s | bytes=%s | mime_type=%s | provider=%s | model=%s | base_url=%s",
                os.path.basename(file_path),
                len(raw_bytes),
                mime_type,
                provider,
                model_name,
                base_url,
            )

            client = create_openai_client(api_key, base_url)
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "请详细描述这张图片的内容。如果图片包含文字，请提取文字。如果是教学相关图片，请说明学科、知识点、图表或题目内容。",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{image_data}"},
                        },
                    ],
                }
            ]

            logger.info(
                "Image parsing LLM request sending | model=%s | has_image=%s | content_parts=%s",
                model_name,
                True,
                len(messages[0]["content"]),
            )
            response = await client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
            )
            result = response.choices[0].message.content or ""
            logger.info(
                "Image parsing LLM response received | model=%s | result_length=%s | result_preview=%s",
                model_name,
                len(result),
                result[:200],
            )
            return f"[图片分析]\n{result}"
        except Exception as e:
            logger.error("Image parsing failed | file=%s | error=%s", os.path.basename(file_path), e, exc_info=True)
            return f"[图片解析失败: {e}]"

    async def _parse_video(
        self,
        file_path: str,
        llm_config: Optional[dict[str, Any]] = None,
        llm_configs: Optional[dict[str, dict[str, Any]]] = None,
        **_: Any,
    ) -> str:
        try:
            import subprocess
            import tempfile

            with tempfile.TemporaryDirectory() as tmpdir:
                output_pattern = os.path.join(tmpdir, "frame_%04d.jpg")
                cmd = [
                    "ffmpeg",
                    "-i",
                    file_path,
                    "-vf",
                    "fps=1/30,scale=640:-1",
                    "-q:v",
                    "3",
                    "-frames:v",
                    "10",
                    output_pattern,
                    "-y",
                    "-loglevel",
                    "quiet",
                ]
                await asyncio.to_thread(subprocess.run, cmd, timeout=60)

                frames = sorted(
                    [
                        os.path.join(tmpdir, f)
                        for f in os.listdir(tmpdir)
                        if f.endswith(".jpg")
                    ]
                )
                if not frames:
                    return "[Video keyframe extraction failed]"

                descriptions = []
                for i, frame_path in enumerate(frames[:5]):
                    desc = await self._parse_image(frame_path, llm_config=llm_config, llm_configs=llm_configs)
                    descriptions.append(f"[Keyframe {i + 1}] {desc}")
                return "\n\n".join(descriptions)
        except FileNotFoundError:
            logger.warning("ffmpeg is not installed; video parsing unavailable")
            return "[Video parsing requires ffmpeg]"
        except Exception as e:
            logger.error("Video parsing failed: %s", e)
            return f"[Video parsing failed: {e}]"


file_parser_service = FileParserService()
