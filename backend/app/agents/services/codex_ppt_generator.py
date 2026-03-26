import asyncio
import json
import logging
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional

from app.agents.agents.ReviewerAgent.reviewer import review_js_code
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.services.filename_utils import sanitize_filename
from app.config import BASE_DIR, settings
from app.entity import TeachingIntent

logger = logging.getLogger(__name__)

MAX_REVIEW_ROUNDS = 2


class CodexPptGeneratorService:
    """使用 Codex CLI + pptxgenjs 生成教学 PPT。"""

    def __init__(self) -> None:
        self._workspace = (BASE_DIR / settings.CODEX_WORKSPACE).resolve()
        self._timeout = settings.CODEX_TIMEOUT
        self._sandbox = settings.CODEX_SANDBOX
        self._model = settings.CODEX_MODEL
    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        reference_summary: str = "",
        rag_context: str = "",
        blueprint: Optional[dict] = None,
    ) -> str:
        """完整生成流程：Codex 生成 JS -> 审查修订 -> Node 执行 -> 输出 PPTX。"""
        topic_str: str = intent.topic or "lesson"
        safe_topic = sanitize_filename(topic_str, max_len=30)
        unique_id = uuid.uuid4().hex[:8]
        js_filename = f"gen_{safe_topic}_{unique_id}.js"
        pptx_filename = f"{safe_topic}_{unique_id}.pptx"

        prompt = self._build_prompt(
            intent=intent,
            js_filename=js_filename,
            pptx_filename=pptx_filename,
            reference_summary=reference_summary,
            rag_context=rag_context,
            blueprint=blueprint,
        )

        logger.info("Calling Codex CLI to generate PPT script: %s", js_filename)
        await self._run_codex(prompt)

        js_path = self._workspace / js_filename
        if not js_path.exists():
            js_path = self._find_generated_js(unique_id)
            if js_path is None:
                raise FileNotFoundError(f"Codex 未生成预期的 JS 文件: {js_filename}")

        for review_round in range(MAX_REVIEW_ROUNDS):
            js_code = js_path.read_text(encoding="utf-8")
            logger.info(
                "[Review round %d/%d] 审查 JS 代码...",
                review_round + 1,
                MAX_REVIEW_ROUNDS,
            )

            review = await review_js_code(
                js_code=js_code,
                intent_dict=intent.model_dump(),
                blueprint=blueprint or {},
            )

            if review.passed:
                logger.info("[Review round %d] 审查通过", review_round + 1)
                break

            logger.info(
                "[Review round %d] 审查未通过，问题: %s",
                review_round + 1,
                review.issues,
            )

            fix_prompt = self._build_fix_prompt(
                original_js=js_code,
                issues=review.issues,
                suggestions=review.suggestions,
                js_filename=js_filename,
            )
            await self._run_codex(fix_prompt)

            js_path = self._workspace / js_filename
            if not js_path.exists():
                js_path = self._find_generated_js(unique_id)
                if js_path is None:
                    logger.warning("修复后未找到 JS 文件，跳出审查循环")
                    break
        else:
            logger.warning(
                "审查 %d 轮后仍未通过，降级继续执行 Node.js",
                MAX_REVIEW_ROUNDS,
            )

        logger.info("Running Node.js to build PPTX: %s", js_path.name)
        await self._run_node(js_path)

        pptx_path = self._workspace / pptx_filename
        if not pptx_path.exists():
            pptx_path = self._find_generated_pptx(unique_id)
            if pptx_path is None:
                raise FileNotFoundError(f"Node.js 未生成预期的 PPTX 文件: {pptx_filename}")

        output_dir = os.path.join(settings.OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        final_path = os.path.join(output_dir, pptx_path.name)
        shutil.move(str(pptx_path), final_path)
        logger.info("PPT 已生成并移动到: %s", final_path)

        try:
            js_path.unlink(missing_ok=True)
        except Exception:
            pass

        return final_path

    def _build_fix_prompt(
        self,
        original_js: str,
        issues: list[str],
        suggestions: str,
        js_filename: str,
    ) -> str:
        """根据审查意见构建修复 prompt。"""
        fix_template = load_prompt_section("reviewer.fix_codex")
        prompt = fix_template.format(
            issues="\n".join(f"- {issue}" for issue in issues),
            suggestions=suggestions,
            original_js=original_js,
            js_filename=js_filename,
        )
        return prompt.replace("\r\n", "  ").replace("\n", "  ")

    def _build_prompt(
        self,
        intent: TeachingIntent,
        js_filename: str,
        pptx_filename: str,
        reference_summary: str,
        rag_context: str,
        blueprint: Optional[dict],
    ) -> str:
        prompt = load_prompt_section("generators.codex_ppt").format(
            js_filename=js_filename,
            pptx_filename=pptx_filename,
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False),
            blueprint_json=json.dumps(blueprint or {}, ensure_ascii=False),
            rag_context=rag_context or "无",
            reference_summary=reference_summary or "无",
        )
        return prompt.replace("\r\n", "  ").replace("\n", "  ")

    async def _run_codex(self, prompt: str) -> None:
        """调用 codex exec 执行 prompt。"""
        codex_bin = shutil.which("codex")
        node_bin = shutil.which("node")
        if not codex_bin or not node_bin:
            raise FileNotFoundError("找不到 codex 或 node CLI，请确保已安装并加入 PATH")

        codex_js_path = (
            Path(str(codex_bin)).parent / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
        )
        str_node_bin = str(node_bin)
        str_codex_bin = str(codex_bin)

        if codex_js_path.exists():
            command = [
                str_node_bin,
                str(codex_js_path),
                "exec",
                "--skip-git-repo-check",
                "--model", self._model,
                "--cd",
                str(self._workspace),
                "--sandbox",
                self._sandbox,
                "-",
            ]
        else:
            command = [
                str_codex_bin,
                "exec",
                "--skip-git-repo-check",
                "--cd",
                str(self._workspace),
                "--sandbox",
                self._sandbox,
                "-",
            ]

        timeout = self._timeout

        def _sync_run():
            process = subprocess.Popen(
                command,
                cwd=str(self._workspace),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
            )

            output_lines: list[str] = []
            try:
                if process.stdin is not None:
                    process.stdin.write(prompt)
                    process.stdin.close()

                if process.stdout is not None:
                    for line in iter(process.stdout.readline, ""):
                        line = line.rstrip("\n\r")
                        if line:
                            logger.info("[Codex] %s", line)
                        output_lines.append(line)

                returncode = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                return -1, "\n".join(output_lines) + f"\n[TIMEOUT] Codex 超时 ({timeout}s)"

            return returncode, "\n".join(output_lines)

        returncode, stdout_text = await asyncio.to_thread(_sync_run)
        if returncode != 0:
            logger.error("Codex CLI 失败 (exit=%s).", returncode)
            raise RuntimeError(f"Codex CLI 执行失败:\n[Output]\n{stdout_text}")

    async def _run_node(self, js_path: Path) -> None:
        """用 Node.js 执行生成的 JS 脚本。"""
        node_bin = shutil.which("node")
        if not node_bin:
            raise FileNotFoundError("找不到 node，请确保已安装 Node.js")

        command = [node_bin, str(js_path)]
        timeout = self._timeout + 60

        def _sync_run():
            process = subprocess.Popen(
                command,
                cwd=str(self._workspace),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
            )

            output_lines = []
            if process.stdout:
                for line in iter(process.stdout.readline, ""):
                    line = line.rstrip("\n\r")
                    if line:
                        logger.info("[Node] %s", line)
                    output_lines.append(line)

            try:
                returncode = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                return -1, "\n".join(output_lines) + f"\n[TIMEOUT] Node.js 超时 ({timeout}s)"
            return returncode, "\n".join(output_lines)

        returncode, stdout_text = await asyncio.to_thread(_sync_run)
        if returncode != 0:
            logger.error("Node.js 失败 (exit=%s).", returncode)
            raise RuntimeError(f"Node.js 执行失败:\n[Output]\n{stdout_text}")

    def _find_generated_js(self, unique_id: str) -> Optional[Path]:
        """按 unique_id 在工作目录中查找 JS 文件。"""
        for file_path in self._workspace.glob(f"*{unique_id}*.js"):
            return file_path
        candidates = sorted(
            self._workspace.glob("gen_*.js"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _find_generated_pptx(self, unique_id: str) -> Optional[Path]:
        """按 unique_id 在工作目录中查找 PPTX 文件。"""
        for file_path in self._workspace.glob(f"*{unique_id}*.pptx"):
            return file_path
        candidates = sorted(
            self._workspace.glob("*.pptx"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None


codex_ppt_generator_service = CodexPptGeneratorService()
