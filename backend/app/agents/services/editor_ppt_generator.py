import logging
import shutil
import uuid
from pathlib import Path
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from app.agents.core.llm_factory import create_agent_llm
from app.agents.services.patch_utils import PatchError, apply_blocks
from app.agents.services.node_sandbox import run_generated_script
from app.config import BASE_DIR, settings
from app.entity import GenerationManifest

logger = logging.getLogger(__name__)

MAX_REVIEW_ROUNDS = 2

class EditorPptGeneratorService:
    def __init__(self) -> None:
        self._workspace_output_root = (BASE_DIR / settings.PPT_RUNTIME_DIR / "output").resolve()
        self._timeout = settings.PPT_SCRIPT_TIMEOUT

    async def generate_edit(
        self,
        session_id: str,
        original_js_path: str,
        user_prompt: str,
        llm_configs: Optional[dict] = None
    ) -> GenerationManifest:
        """
        Edit an existing pptxgenjs script based on user prompt,
        return a GenerationManifest with the new PPTX as primary and JS as asset.
        """
        original_js = Path(original_js_path)
        if not original_js.exists():
            raise FileNotFoundError(f"Original JS not found: {original_js_path}")
            
        original_code = original_js.read_text(encoding="utf-8")
        
        # Call LLM for diff/patch
        new_code = await self._generate_patch_and_apply(original_code, user_prompt, llm_configs)
        
        unique_id = uuid.uuid4().hex[:8]
        new_js_filename = f"edited_{unique_id}.js"
        new_pptx_filename = f"edited_{unique_id}.pptx"
        
        session_workspace = self._prepare_session_workspace(session_id)
        new_js_path = session_workspace / new_js_filename
        new_js_path.write_text(new_code, encoding="utf-8")
        
        # Review loop (Run Node.js, if it crashes, use LLM to fix)
        for review_round in range(MAX_REVIEW_ROUNDS):
            logger.info("[Editor Review round %d/%d]", review_round + 1, MAX_REVIEW_ROUNDS)
            
            try:
                # Run node
                logger.info("Running Node.js for edited script...")
                await self._run_node(new_js_path, session_workspace)
                
                # If we get here, node ran successfully and didn't raise
                logger.info("[Editor Review round %d] Node.js execution passed!", review_round + 1)
                break
            except RuntimeError as e:
                node_error = str(e)
                logger.warning(f"Editor node execution failed: {node_error}")
                
                if review_round == MAX_REVIEW_ROUNDS - 1:
                    logger.error("Reached max review rounds, failing.")
                    raise
                    
                # Need to fix the code using node's crash log
                logger.info("Sending Node.js crash log to LLM for fixing...")
                new_code = await self._fix_code_with_llm(
                    new_code, 
                    [node_error], 
                    "由于语法错误导致生成失败。请修复上面的报错，特别是缺少括号或错乱的块符号问题。", 
                    llm_configs
                )
                new_js_path.write_text(new_code, encoding="utf-8")
        
        pptx_path = session_workspace / new_pptx_filename
        if not pptx_path.exists():
            pptx_path = self._find_generated_pptx(session_workspace, unique_id)
            if not pptx_path:
                raise FileNotFoundError("Node.js didn't generate edited PPTX file.")
                
        final_output_dir = Path(settings.OUTPUT_DIR) / session_id
        final_output_dir.mkdir(parents=True, exist_ok=True)

        final_js = final_output_dir / new_js_filename
        final_pptx = final_output_dir / new_pptx_filename

        shutil.move(str(new_js_path), str(final_js))
        shutil.move(str(pptx_path), str(final_pptx))

        return GenerationManifest(
            primary=str(final_pptx),
            kind="ppt",
            assets={"script": [str(final_js)]},
        )

    async def _generate_patch_and_apply(self, original_code: str, user_prompt: str, llm_configs: Optional[dict]) -> str:
        llm = create_agent_llm({"llm_configs": llm_configs or {}}, "editor")
        
        prompt_tmpl = ChatPromptTemplate.from_messages([
            ("system", 
             "你是一个熟练的 pptxgenjs (JavaScript) 工程师。\n"
             "下面是当前的 PPT 生成代码：\n"
             "```javascript\n{original_code}\n```\n"
             "请根据用户的诉求修改代码。为了节省上下文并提高准确性，请只输出修改块。\n"
             "请使用如下块格式：\n"
             "<<<<\n"
             "你要替换的原始代码 (必须与原文连字符和空格完全一致)\n"
             "====\n"
             "新的代码\n"
             ">>>>\n"
             "你可以输出多个这样的块来修改不同位置。"
            ),
            ("user", "用户的修改要求是：{user_prompt}\n请输出修改块。")
        ])
        
        messages = prompt_tmpl.format_messages(original_code=original_code, user_prompt=user_prompt)
        res = await llm.ainvoke(messages)
        logger.info(f"Editor diff response:\n{res.content}")
        try:
            return apply_blocks(original_code, str(res.content))
        except PatchError as exc:
            logger.warning("修改块无法应用，要求模型修正后重试: %s", exc)

        res = await llm.ainvoke(messages + [
            AIMessage(content=str(res.content)),
            HumanMessage(content=(
                "上面的修改块无法应用。请重新输出：<<<<、====、>>>> 三种标记各占一行，"
                "原始代码必须逐字符复制自当前代码（包括缩进）。"
            )),
        ])
        logger.info(f"Editor diff response (retry):\n{res.content}")
        return apply_blocks(original_code, str(res.content))

    async def _fix_code_with_llm(self, current_code: str, issues: list[str], suggestions: str, llm_configs: Optional[dict]) -> str:
         llm = create_agent_llm({"llm_configs": llm_configs or {}}, "editor")
         prompt_tmpl = ChatPromptTemplate.from_messages([
             ("system", "你是一个修复代码错误的引擎。输出修改块格式(<<<< ==== >>>>)"),
             ("user", "代码:\n```javascript\n{current_code}\n```\n出现错误:\n{issues}\n建议:{suggestions}\n请按块输出修复内容。")
         ])
         
         chain = prompt_tmpl | llm
         res = await chain.ainvoke({"current_code": current_code, "issues": "\\n".join(issues), "suggestions": suggestions})
         return apply_blocks(current_code, str(res.content))
         
    async def _run_node(self, js_path: Path, workdir: Path) -> None:
        """在沙箱中执行生成的 Node.js 脚本（见 node_sandbox）。"""
        await run_generated_script(
            js_path=js_path,
            workdir=workdir,
            runtime_root=self._workspace_output_root.parent,
            timeout=self._timeout + 60,
            log_prefix="Node Editor",
        )

    def _prepare_session_workspace(self, session_id: str) -> Path:
        session_workspace = self._workspace_output_root / session_id
        session_workspace.mkdir(parents=True, exist_ok=True)
        return session_workspace

    def _find_generated_pptx(self, workdir: Path, unique_id: str) -> Optional[Path]:
        for file_path in workdir.glob(f"*{unique_id}*.pptx"):
            return file_path
        candidates = sorted(workdir.glob("*.pptx"), key=lambda path: path.stat().st_mtime, reverse=True)
        return candidates[0] if candidates else None

editor_ppt_generator_service = EditorPptGeneratorService()
