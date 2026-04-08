"""文档摘要技能集合"""

from .pdf_summarizer import PDFSummarizerSkill
from .word_summarizer import WordSummarizerSkill
from .text_summarizer import TextSummarizerSkill

__all__ = ["PDFSummarizerSkill", "WordSummarizerSkill", "TextSummarizerSkill"]
