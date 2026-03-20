import asyncio
import json
import logging
import os
import shlex
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional

from app.config import settings, BASE_DIR
from app.models import TeachingIntent

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Codex 调用的 Prompt 模板
# ─────────────────────────────────────────────
CODEX_PPT_PROMPT = """请在当前目录下生成一个名为 `{js_filename}` 的 Node.js 脚本。
该脚本使用 pptxgenjs 库创建教学 PPT 课件，运行后生成 `{pptx_filename}` 文件。

【教学需求】
{intent_json}

【课件蓝图/大纲】
{blueprint_json}

【RAG 知识库补充内容】
{rag_context}

【参考资料摘要】
{reference_summary}

生成要求：
1. 使用 `const PptxGenJS = require("pptxgenjs")` 和 `./pptxgenjs_helpers/` 下的辅助模块
2. 幻灯片使用 LAYOUT_WIDE (13.333 × 7.5 英寸)，中文字体 Microsoft YaHei
3. 包含封面页、目录页、多个内容页（每页 3-5 个要点）和总结页
4. 适当使用图表 (pptx.ChartType.bar / doughnut 等)、SVG 插图和卡片式布局
5. 每页添加页脚（课程名 + 页码），使用 warnIfSlideHasOverlaps 和 warnIfSlideElementsOutOfBounds 检查布局
6. 最后使用 `pptx.writeFile({{ fileName: "{pptx_filename}" }})` 保存
7. 总页数 10-20 页为宜
8. 只生成 JS 文件，不要修改其他任何文件
"""


class CodexPptGeneratorService:
    """使用 Codex CLI + pptxgenjs 生成教学 PPT"""

    def __init__(self) -> None:
        self._workspace = (BASE_DIR / settings.CODEX_WORKSPACE).resolve()
        self._timeout = settings.CODEX_TIMEOUT
        self._sandbox = settings.CODEX_SANDBOX

    # ── 公共入口 ──

    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        reference_summary: str = "",
        rag_context: str = "",
        blueprint: Optional[dict] = None,
    ) -> str:
        """完整生成流程：Codex 生成 JS → Node 执行 → 移动 PPTX 到输出目录

        Returns:
            生成的 PPTX 文件的绝对路径
        """
        # 1. 准备文件名
        topic_str: str = intent.topic or "lesson"
        safe_topic = topic_str.replace(" ", "_")[:30]
        hex_str: str = uuid.uuid4().hex
        unique_id = hex_str[:8]
        js_filename = f"gen_{safe_topic}_{unique_id}.js"
        pptx_filename = f"{safe_topic}_{unique_id}.pptx"

        # 2. 构建 prompt
        prompt = self._build_prompt(
            intent=intent,
            js_filename=js_filename,
            pptx_filename=pptx_filename,
            reference_summary=reference_summary,
            rag_context=rag_context,
            blueprint=blueprint,
        )

        # 3. 调用 Codex CLI 生成 JS 文件
        logger.info(f"Calling Codex CLI to generate PPT script: {js_filename}")
        await self._run_codex(prompt)

        js_path = self._workspace / js_filename
        if not js_path.exists():
            # Codex 可能使用了不同的文件名，尝试查找
            js_path = self._find_generated_js(unique_id)
            if js_path is None:
                raise FileNotFoundError(
                    f"Codex 未生成预期的 JS 文件: {js_filename}"
                )

        # 4. 用 Node.js 执行生成 PPTX
        logger.info(f"Running Node.js to build PPTX: {js_path.name}")
        await self._run_node(js_path)

        # 查找生成的 PPTX
        pptx_path = self._workspace / pptx_filename
        if not pptx_path.exists():
            pptx_path = self._find_generated_pptx(unique_id)
            if pptx_path is None:
                raise FileNotFoundError(
                    f"Node.js 未生成预期的 PPTX 文件: {pptx_filename}"
                )

        # 5. 移动到输出目录
        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        final_path = os.path.join(output_dir, pptx_path.name)
        shutil.move(str(pptx_path), final_path)
        logger.info(f"PPT 已生成并移动到: {final_path}")

        # 6. 清理临时 JS 文件
        try:
            js_path.unlink(missing_ok=True)
        except Exception:
            pass

        return final_path

    # ── 内部方法 ──

    def _build_prompt(
        self,
        intent: TeachingIntent,
        js_filename: str,
        pptx_filename: str,
        reference_summary: str,
        rag_context: str,
        blueprint: Optional[dict],
    ) -> str:
        # 使用不带 indent 的 json.dumps，避免生成本身包含大量换行的 JSON
        prompt = CODEX_PPT_PROMPT.format(
            js_filename=js_filename,
            pptx_filename=pptx_filename,
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False),
            blueprint_json=json.dumps(blueprint or {}, ensure_ascii=False),
            rag_context=rag_context or "无",
            reference_summary=reference_summary or "无",
        )
        
        # 核心修复：Windows 系统下通过 npm 安装的全局包运行的是 .cmd (或 .ps1) 脚本
        # 传递多行参数给 .cmd 脚本里的 %* 时，CMD 解析器会粗暴地在第一个换行符处截断整个命令。
        # 导致大模型只收到最初的第一句提示词，并且丢弃了所有 JSON 附带的数据。
        # 解决方案：将所有的回车或换行全部替换为空格，把几百近千字的 Prompt 压缩成一行单字符串传过去。
        return prompt.replace('\r\n', '  ').replace('\n', '  ')

    async def _run_codex(self, prompt: str) -> None:
        """调用 codex exec 执行 prompt"""
        codex_bin = shutil.which("codex")
        if not codex_bin:
            raise FileNotFoundError(
                "找不到 codex CLI，请确保已安装并加入 PATH"
            )

        command = [
            codex_bin, "exec",
            "--skip-git-repo-check",
            "--cd", str(self._workspace),
            "--sandbox", self._sandbox,
            "--full-auto",
            prompt,
        ]

        def _sync_run():
            process = subprocess.Popen(
                command,
                cwd=str(self._workspace),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # 把 stderr 合并到 stdout 以便顺序读取
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False
            )
            
            output_lines = []
            if process.stdout:
                for line in iter(process.stdout.readline, ""):
                    line = line.rstrip('\n\r')
                    if line:
                        logger.info(f"[Codex] {line}")
                    output_lines.append(line)
                    
            returncode = process.wait()
            return returncode, "\n".join(output_lines)

        # 调试阶段：取消超时限制，让其一直运行直到出结果
        returncode, stdout_text = await asyncio.to_thread(_sync_run)

        if returncode != 0:
            logger.error(f"Codex CLI 失败 (exit={returncode}).")
            raise RuntimeError(
                f"Codex CLI 执行失败:\n[Output]\n{stdout_text}"
            )

    async def _run_node(self, js_path: Path) -> None:
        """用 Node.js 执行生成的 JS 脚本"""
        node_bin = shutil.which("node")
        if not node_bin:
            raise FileNotFoundError("找不到 node，请确保已安装 Node.js")

        command = [node_bin, str(js_path)]

        def _sync_run():
            process = subprocess.Popen(
                command,
                cwd=str(self._workspace),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False
            )
            
            output_lines = []
            if process.stdout:
                for line in iter(process.stdout.readline, ""):
                    line = line.rstrip('\n\r')
                    if line:
                        logger.info(f"[Node] {line}")
                    output_lines.append(line)
            
            returncode = process.wait()
            return returncode, "\n".join(output_lines)

        # 调试阶段：取消超时限制
        returncode, stdout_text = await asyncio.to_thread(_sync_run)

        if returncode != 0:
            logger.error(f"Node.js 失败 (exit={returncode}).")
            raise RuntimeError(
                f"Node.js 执行失败:\n[Output]\n{stdout_text}"
            )

    def _find_generated_js(self, unique_id: str) -> Optional[Path]:
        """按 unique_id 在工作目录中查找 JS 文件"""
        for f in self._workspace.glob(f"*{unique_id}*.js"):
            return f
        # fallback: 找最近生成的 gen_*.js
        candidates = sorted(
            self._workspace.glob("gen_*.js"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _find_generated_pptx(self, unique_id: str) -> Optional[Path]:
        """按 unique_id 在工作目录中查找 PPTX 文件"""
        for f in self._workspace.glob(f"*{unique_id}*.pptx"):
            return f
        candidates = sorted(
            self._workspace.glob("*.pptx"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None


# 全局实例
codex_ppt_generator_service = CodexPptGeneratorService()
