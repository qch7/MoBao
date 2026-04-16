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
from app.entity import TeachingIntent, GenerationManifest

logger = logging.getLogger(__name__)

MAX_REVIEW_ROUNDS = 2


class CodexPptGeneratorService:
    """Generate PPT files with Codex CLI and pptxgenjs."""

    def __init__(self) -> None:
        self._workspace = (BASE_DIR / settings.CODEX_WORKSPACE).resolve()
        self._workspace_output_root = self._workspace / "output"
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
        enable_web_search: bool = False,
        enable_ai_image: bool = False,
    ) -> GenerationManifest:
        """Run the full Codex -> review -> Node.js -> move-artifacts flow."""
        topic_str = intent.topic or "lesson"
        safe_topic = sanitize_filename(topic_str, max_len=30)
        unique_id = uuid.uuid4().hex[:8]
        js_filename = f"gen_{safe_topic}_{unique_id}.js"
        pptx_filename = f"{safe_topic}_{unique_id}.pptx"

        session_workspace = self._prepare_session_workspace(session_id)
        helper_import_path = self._helper_import_path_for(session_workspace)

        prompt = self._build_prompt(
            intent=intent,
            js_filename=js_filename,
            pptx_filename=pptx_filename,
            reference_summary=reference_summary,
            rag_context=rag_context,
            blueprint=blueprint,
            helper_import_path=helper_import_path,
            enable_web_search=enable_web_search,
            enable_ai_image=enable_ai_image,
        )

        logger.info("Calling Codex CLI to generate PPT script: %s", js_filename)
        await self._run_codex(prompt, session_workspace)

        js_path = session_workspace / js_filename
        if not js_path.exists():
            js_path = self._find_generated_js(session_workspace, unique_id)
            if js_path is None:
                raise FileNotFoundError(f"Codex did not generate expected JS file: {js_filename}")

        for review_round in range(MAX_REVIEW_ROUNDS):
            js_code = js_path.read_text(encoding="utf-8")
            logger.info(
                "[Review round %d/%d] Reviewing generated JS...",
                review_round + 1,
                MAX_REVIEW_ROUNDS,
            )

            review = await review_js_code(
                js_code=js_code,
                intent_dict=intent.model_dump(),
                blueprint=blueprint or {},
                js_filename=js_filename,
            )

            if review.passed:
                logger.info("[Review round %d] Review passed", review_round + 1)
                break

            logger.info(
                "[Review round %d] Review failed with issues: %s",
                review_round + 1,
                review.issues,
            )

            fix_prompt = self._build_fix_prompt(
                original_js=js_code,
                issues=review.issues,
                suggestions=review.suggestions,
                js_filename=js_filename,
            )
            await self._run_codex(fix_prompt, session_workspace)

            js_path = session_workspace / js_filename
            if not js_path.exists():
                js_path = self._find_generated_js(session_workspace, unique_id)
                if js_path is None:
                    logger.warning("JS file was not found after review fix round, stop reviewing")
                    break
        else:
            logger.warning(
                "JS still did not pass after %d review rounds, continuing to Node.js build",
                MAX_REVIEW_ROUNDS,
            )

        logger.info("Running Node.js to build PPTX: %s", js_path.name)
        await self._run_node(js_path, session_workspace)

        pptx_path = session_workspace / pptx_filename
        if not pptx_path.exists():
            pptx_path = self._find_generated_pptx(session_workspace, unique_id)
            if pptx_path is None:
                raise FileNotFoundError(f"Node.js did not generate expected PPTX file: {pptx_filename}")

        final_output_dir = Path(settings.OUTPUT_DIR) / session_id
        moved_files = self._move_session_artifacts(session_workspace, final_output_dir)
        final_pptx_path = moved_files.get(pptx_filename)
        if final_pptx_path is None:
            raise FileNotFoundError(
                f"Expected PPTX {pptx_filename} was not moved to final output directory {final_output_dir}"
            )

        logger.info(
            "Moved generated artifacts from %s to %s",
            session_workspace,
            final_output_dir,
        )

        # Classify moved files into manifest assets by suffix
        assets: dict[str, list[str]] = {}
        for name, fpath in moved_files.items():
            if name == pptx_filename:
                continue  # primary, not an asset
            suffix = Path(name).suffix.lower()
            if suffix == ".js":
                assets.setdefault("script", []).append(str(fpath))
            elif suffix == ".png":
                assets.setdefault("image", []).append(str(fpath))

        return GenerationManifest(
            primary=str(final_pptx_path),
            kind="ppt",
            assets=assets,
        )

    def _build_fix_prompt(
        self,
        original_js: str,
        issues: list[str],
        suggestions: str,
        js_filename: str,
    ) -> str:
        """Build a follow-up prompt for fixing reviewed JS."""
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
        helper_import_path: str,
        enable_web_search: bool = False,
        enable_ai_image: bool = False,
    ) -> str:
        prompt = load_prompt_section("generators.codex_ppt.file_operation_constraints")
        prompt += load_prompt_section("generators.codex_ppt.skill_usage")

        # 深度调研模式：根据前端开关加入对应提示词
        if enable_web_search:
            prompt += load_prompt_section("generators.codex_ppt.web_search")
        if enable_ai_image:
            prompt += load_prompt_section("generators.codex_ppt.ai_image")

        prompt += load_prompt_section("generators.codex_ppt.input").format(
            js_filename=js_filename,
            pptx_filename=pptx_filename,
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False),
            blueprint_json=json.dumps(blueprint or {}, ensure_ascii=False),
            rag_context=rag_context or "none",
            reference_summary=reference_summary or "none",
        )
        prompt += load_prompt_section("generators.codex_ppt.output_requirements").format(
            pptx_filename=pptx_filename,
        )
        return prompt.replace("\r\n", "  ").replace("\n", "  ")

    async def _run_codex(self, prompt: str, workdir: Path) -> None:
        """Run codex exec in the session-scoped workspace."""
        codex_bin = shutil.which("codex")
        node_bin = shutil.which("node")
        if not codex_bin or not node_bin:
            raise FileNotFoundError("codex or node CLI was not found in PATH")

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
                str(workdir),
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
                str(workdir),
                "--sandbox",
                self._sandbox,
                "-",
            ]

        timeout = self._timeout

        def _sync_run() -> tuple[int, str]:
            process = subprocess.Popen(
                command,
                cwd=str(workdir),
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
                return -1, "\n".join(output_lines) + f"\n[TIMEOUT] Codex timeout after {timeout}s"

            return returncode, "\n".join(output_lines)

        returncode, stdout_text = await asyncio.to_thread(_sync_run)
        if returncode != 0:
            logger.error("Codex CLI failed (exit=%s).", returncode)
            raise RuntimeError(f"Codex CLI execution failed:\n[Output]\n{stdout_text}")

    async def _run_node(self, js_path: Path, workdir: Path) -> None:
        """Execute the generated Node.js script inside the session workspace."""
        node_bin = shutil.which("node")
        if not node_bin:
            raise FileNotFoundError("node CLI was not found in PATH")

        command = [node_bin, str(js_path)]
        timeout = self._timeout + 60

        def _sync_run() -> tuple[int, str]:
            process = subprocess.Popen(
                command,
                cwd=str(workdir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                shell=False,
            )

            output_lines: list[str] = []
            if process.stdout is not None:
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
                return -1, "\n".join(output_lines) + f"\n[TIMEOUT] Node.js timeout after {timeout}s"

            return returncode, "\n".join(output_lines)

        returncode, stdout_text = await asyncio.to_thread(_sync_run)
        if returncode != 0:
            logger.error("Node.js failed (exit=%s).", returncode)
            raise RuntimeError(f"Node.js execution failed:\n[Output]\n{stdout_text}")

    def _prepare_session_workspace(self, session_id: str) -> Path:
        session_workspace = self._workspace_output_root / session_id
        session_workspace.mkdir(parents=True, exist_ok=True)
        return session_workspace

    def _helper_import_path_for(self, session_workspace: Path) -> str:
        helper_dir = self._workspace / "pptxgenjs_helpers"
        return os.path.relpath(helper_dir, session_workspace).replace("\\", "/")

    def _find_generated_js(self, workdir: Path, unique_id: str) -> Optional[Path]:
        """Find the generated JS file inside the session workspace."""
        for file_path in workdir.glob(f"*{unique_id}*.js"):
            return file_path

        candidates = sorted(
            workdir.glob("gen_*.js"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _find_generated_pptx(self, workdir: Path, unique_id: str) -> Optional[Path]:
        """Find the generated PPTX file inside the session workspace."""
        for file_path in workdir.glob(f"*{unique_id}*.pptx"):
            return file_path

        candidates = sorted(
            workdir.glob("*.pptx"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _move_session_artifacts(self, session_workspace: Path, final_output_dir: Path) -> dict[str, Path]:
        allowed_suffixes = {".js", ".png", ".txt", ".pptx"}
        moved_files: dict[str, Path] = {}
        final_output_dir.mkdir(parents=True, exist_ok=True)

        for file_path in sorted(session_workspace.iterdir()):
            if not file_path.is_file() or file_path.suffix.lower() not in allowed_suffixes:
                continue

            target_path = final_output_dir / file_path.name
            if target_path.exists():
                target_path.unlink()
            shutil.move(str(file_path), str(target_path))
            moved_files[file_path.name] = target_path

        return moved_files


codex_ppt_generator_service = CodexPptGeneratorService()
