"""墨宝自研 Agent PPT 引擎。

大模型以工具调用的方式逐页编写 pptxgenjs 页面模块（theme.js、slide_01.js …），
由 pptxgenjs_helpers/deck_runner.js 统一套用主题、页脚、页码并做布局检查，
构建在 Node.js 权限沙箱（node_sandbox）中执行。Agent 根据构建报告（报错 / 越界 / 文字溢出 /
严重重叠）自行修正，结束前由审查智能体对照蓝图审查内容。

与之前的 Codex CLI 方案相比：模型没有 shell，只能读写本次工作目录里的页面文件、触发沙箱构建，
攻击面小得多；也不依赖外部 CLI 和账号。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Optional

from openai import APIConnectionError, AsyncOpenAI, BadRequestError

from app.agents.core.model_config import resolve_model_config
from app.agents.core.openai_client import create_openai_client
from app.agents.agents.ReviewerAgent.reviewer import review_deck_content
from app.agents.core.prompt_loader import load_prompt_section
from app.agents.services.filename_utils import sanitize_filename
from app.agents.services.node_sandbox import NodeSandboxError, run_generated_script
from app.config import BASE_DIR, settings
from app.entity import GenerationManifest, TeachingIntent

logger = logging.getLogger(__name__)

REPORT_MARKER = "@@DECK_REPORT@@"
EDITABLE_FILE_RE = re.compile(r"^(theme|slide_\d{2})\.js$")
SLIDE_FILE_RE = re.compile(r"^slide_\d{2}\.js$")
TITLE_RE = re.compile(r"""title\s*:\s*(["'`])(.+?)\1""")

MAX_FILE_CHARS = 24_000          # 单个页面文件的最大长度
MAX_TOOL_RESULT_CHARS = 6_000    # 回传给模型的单个工具结果长度
MAX_CONTEXT_CHARS = 6_000        # 知识库 / 参考资料注入长度
COMPACT_THRESHOLD_CHARS = 150_000  # 对话超过该长度时压缩早期写入的文件内容
MAX_WEB_SEARCHES = 5
MAX_IDLE_REPLIES = 3             # 模型连续不调用工具的次数上限
MIN_SLIDES = 3
CONNECTION_RETRY_DELAYS = (5, 15, 30, 60)  # 模型接口短暂断连时的重试间隔（秒），避免丢掉已写好的页面


class AgentPptError(RuntimeError):
    """Agent 未能产出可用的课件。"""


def _clip(text: str, limit: int) -> str:
    text = text or ""
    return text if len(text) <= limit else text[:limit] + f"\n……（已截断，共 {len(text)} 字符）"


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


_PATH_PARAM = {"type": "string", "description": "文件名：theme.js，或 slide_01.js 这样两位编号的页面文件"}

BASE_TOOLS = [
    _tool(
        "write_file",
        "创建或整体覆盖一个文件（theme.js 或 slide_XX.js）。可以在一次回复中并行调用多次。",
        {"path": _PATH_PARAM, "content": {"type": "string", "description": "完整的文件内容"}},
        ["path", "content"],
    ),
    _tool(
        "edit_file",
        "把文件中唯一出现的一段原文 old_string 替换为 new_string，用于小范围修改。",
        {
            "path": _PATH_PARAM,
            "old_string": {"type": "string", "description": "要替换的原文，必须与文件内容完全一致且只出现一次"},
            "new_string": {"type": "string", "description": "替换后的内容"},
        },
        ["path", "old_string", "new_string"],
    ),
    _tool("read_file", "读取文件内容（带行号）。", {"path": _PATH_PARAM}, ["path"]),
    _tool("delete_file", "删除一个页面文件。调整页面后注意保持编号连续。", {"path": _PATH_PARAM}, ["path"]),
    _tool("list_files", "列出当前所有页面文件及其标题。", {}, []),
    _tool(
        "build_deck",
        "构建整份课件并返回报告：每页的报错（含行号）、元素越界、文字溢出、严重重叠。",
        {},
        [],
    ),
    _tool(
        "finish",
        "课件完成后调用：构建必须没有错误。调用后会进行内容审查，如有审查意见需修改后再次调用。",
        {"summary": {"type": "string", "description": "一句话概括课件结构"}},
        ["summary"],
    ),
]

WEB_SEARCH_TOOL = _tool(
    "web_search",
    f"联网搜索资料，用于补充权威、准确的教学内容（最多 {MAX_WEB_SEARCHES} 次）。",
    {"query": {"type": "string", "description": "搜索关键词"}},
    ["query"],
)


def _module_expr(code: str) -> str:
    """把一个 CommonJS 模块的源码包成立即执行函数表达式，返回其 module.exports。"""
    return (
        "(function () {\n"
        "const module = { exports: {} };\n"
        "const exports = module.exports;\n"
        f"{code}\n"
        "return module.exports;\n"
        "})()"
    )


def _parse_report(output: str) -> dict:
    for line in reversed((output or "").splitlines()):
        if line.startswith(REPORT_MARKER):
            return json.loads(line[len(REPORT_MARKER):])
    raise AgentPptError("构建脚本没有返回报告")


def _layout_problems(slide: dict) -> int:
    issues = slide.get("issues") or {}
    return int(issues.get("severeOverlaps", 0)) + int(issues.get("outOfBounds", 0)) + int(issues.get("textOverflow", 0))


def _format_report(report: dict) -> str:
    slides = report.get("slides") or []
    errors = [s for s in slides if s.get("error")]
    problems = [s for s in slides if not s.get("error") and _layout_problems(s)]
    lines = [f"构建完成：共 {len(slides)} 页。"]
    if errors:
        lines.append(f"出错 {len(errors)} 页（必须修复）：")
        for s in errors:
            err = s["error"]
            lines.append(f"- {s['file']}［{err.get('stage')}］{err.get('location')}：{err.get('message')}")
            if err.get("snippet"):
                lines.append("    " + err["snippet"].replace("\n", "\n    "))
    if problems:
        lines.append(f"布局问题 {len(problems)} 页：")
        for s in problems:
            i = s["issues"]
            lines.append(
                f"- {s['file']}：越界 {i['outOfBounds']}，文字溢出 {i['textOverflow']}，严重重叠 {i['severeOverlaps']}"
            )
            lines += [f"    · {m}" for m in (s.get("messages") or [])[:4]]
    plain = sum((s.get("issues") or {}).get("overlaps", 0) for s in slides)
    if plain:
        lines.append(f"另有 {plain} 处普通重叠（如文字叠放在色块上，属有意设计可忽略）。")
    if not errors and not problems:
        lines.append("所有页面构建成功，没有发现布局问题。")
    lines.append("页面清单：" + "；".join(f"{s['index']}. {s.get('title') or s['file']}" for s in slides))
    return "\n".join(lines)


class _DeckAgent:
    """一次 PPT 生成任务中的 Agent 循环与工具实现。"""

    def __init__(
        self,
        *,
        workdir: Path,
        runtime: Path,
        client: AsyncOpenAI,
        model: str,
        task_message: str,
        intent_dict: dict,
        blueprint: dict,
        llm_configs: Optional[dict],
        enable_web_search: bool,
        deadline: float,
        progress_callback=None,
    ) -> None:
        self.workdir = workdir
        self.runtime = runtime
        self.client = client
        self.model = model
        self.intent_dict = intent_dict
        self.blueprint = blueprint
        self.llm_configs = llm_configs
        self.deadline = deadline
        self.progress_callback = progress_callback
        self.tools = BASE_TOOLS + ([WEB_SEARCH_TOOL] if enable_web_search else [])
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": load_prompt_section("generators.agent_ppt.system")},
            {"role": "user", "content": task_message},
        ]
        self.last_report: Optional[dict] = None
        self.dirty = True
        self.finished = False
        self.review_digest = None
        self.review_result = None
        self.layout_warned = False
        self.web_searches = 0
        self.steps = 0
        self.builds = 0
        self.tokens = {"prompt": 0, "completion": 0}
        self.max_tokens = max(settings.PPT_AGENT_MAX_TOKENS, settings.LLM_MAX_TOKENS)

    async def _complete(self, timeout: float):
        """请求模型；若模型不接受较大的 max_tokens，自动降到 LLM_MAX_TOKENS 重试一次；断连时退避重试。"""
        deadline = time.monotonic() + timeout
        delays = iter(CONNECTION_RETRY_DELAYS)
        while True:
            try:
                return await asyncio.wait_for(
                    self.client.chat.completions.create(
                        model=self.model,
                        messages=self.messages,
                        tools=self.tools,
                        tool_choice="auto",
                        temperature=0.4,
                        max_tokens=self.max_tokens,
                    ),
                    timeout=max(deadline - time.monotonic(), 0),
                )
            except APIConnectionError as exc:
                delay = next(delays, None)
                if delay is None or time.monotonic() + delay >= deadline:
                    raise
                logger.warning("[PPT Agent] 模型连接失败，%s 秒后重试: %s", delay, exc)
                await asyncio.sleep(delay)
            except BadRequestError as exc:
                if self.max_tokens <= settings.LLM_MAX_TOKENS or "token" not in str(exc).lower():
                    raise
                logger.warning(
                    "[PPT Agent] 模型不接受 max_tokens=%s，降到 %s: %s", self.max_tokens, settings.LLM_MAX_TOKENS, exc
                )
                self.max_tokens = settings.LLM_MAX_TOKENS

    # ------------------------------------------------------------------ 循环
    async def run(self) -> None:
        idle = 0
        while not self.finished:
            if self.steps >= settings.PPT_AGENT_MAX_STEPS:
                logger.warning("[PPT Agent] 达到最大轮数 %s，停止", settings.PPT_AGENT_MAX_STEPS)
                return
            remaining = self.deadline - time.monotonic()
            if remaining <= 5:
                logger.warning("[PPT Agent] 达到时间上限 %ss，停止", settings.PPT_AGENT_TIMEOUT)
                return
            self.steps += 1
            if self.progress_callback:
                await self.progress_callback(f"PPT Agent 第 {self.steps} 轮 · 已编写 {len(self._slide_files())} 页")
            self._compact_history()
            try:
                response = await self._complete(timeout=remaining)
            except asyncio.TimeoutError:
                logger.warning("[PPT Agent] 模型响应超时，停止")
                return
            if response.usage:
                self.tokens["prompt"] += response.usage.prompt_tokens or 0
                self.tokens["completion"] += response.usage.completion_tokens or 0

            choice = response.choices[0]
            message = choice.message
            tool_calls = message.tool_calls or []
            truncated = choice.finish_reason == "length"
            if truncated:
                # 截断只影响最后一个工具调用：参数是完整 JSON 的调用照常执行，半截的丢弃
                complete = [tc for tc in tool_calls if self._complete_arguments(tc.function.arguments)]
                logger.warning(
                    "[PPT Agent] step=%d 输出被截断，保留 %d/%d 个完整的工具调用",
                    self.steps, len(complete), len(tool_calls),
                )
                tool_calls = complete
                if not tool_calls:
                    self.messages.append({"role": "assistant", "content": message.content or "（输出过长被截断）"})
                    self.messages.append({"role": "user", "content": self._truncation_notice(executed=False)})
                    continue
            if not tool_calls:
                idle += 1
                self.messages.append({"role": "assistant", "content": message.content or ""})
                if idle >= MAX_IDLE_REPLIES:
                    logger.warning("[PPT Agent] 模型连续 %d 次未调用工具，停止", idle)
                    return
                self.messages.append({
                    "role": "user",
                    "content": "请通过工具继续完成课件；全部页面写完并构建通过后调用 finish。",
                })
                continue

            idle = 0
            self.messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments or "{}"},
                    }
                    for tc in tool_calls
                ],
            })
            for tc in tool_calls:
                if self.progress_callback:
                    labels = {"build_deck": "正在构建并检查 PPT 布局", "finish": "正在检查 PPT 并审查内容", "web_search": "正在检索教学资料"}
                    await self.progress_callback(labels.get(tc.function.name, f"正在编写 PPT · 已有 {len(self._slide_files())} 页"))
                result = await self._call_tool(tc.function.name, tc.function.arguments)
                logger.info(
                    "[PPT Agent] step=%d %s → %s", self.steps, tc.function.name, result.splitlines()[0][:120] if result else ""
                )
                self.messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": _clip(result, MAX_TOOL_RESULT_CHARS),
                })
            if truncated:
                self.messages.append({"role": "user", "content": self._truncation_notice(executed=True)})

    @staticmethod
    def _complete_arguments(raw: Optional[str]) -> bool:
        try:
            return isinstance(json.loads(raw or ""), dict)
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _truncation_notice(executed: bool) -> str:
        head = (
            "上一条回复超过长度上限被截断：完整的工具调用已执行（结果见上），最后一个不完整的调用被丢弃。"
            if executed
            else "上一条回复超过长度上限被截断，其中的工具调用都没有执行。"
        )
        return head + "请用 list_files 确认已有文件后继续，每次回复最多写 2 页，代码保持精简。"

    def _compact_history(self) -> None:
        """对话过长时，把较早轮次里 write_file 的完整内容替换为占位说明（文件内容可随时 read_file）。"""
        size = sum(len(json.dumps(m, ensure_ascii=False)) for m in self.messages)
        if size <= COMPACT_THRESHOLD_CHARS:
            return
        for message in self.messages[2:-8]:
            for tc in message.get("tool_calls") or []:
                fn = tc["function"]
                if fn["name"] != "write_file":
                    continue
                try:
                    args = json.loads(fn["arguments"])
                except Exception:
                    continue
                if isinstance(args, dict) and len(str(args.get("content", ""))) > 200:
                    args["content"] = "（早期写入的内容已省略，需要时用 read_file 查看最新内容）"
                    fn["arguments"] = json.dumps(args, ensure_ascii=False)

    async def _call_tool(self, name: str, raw_arguments: Optional[str]) -> str:
        try:
            args = json.loads(raw_arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError
        except (ValueError, TypeError):
            return "工具参数不是合法的 JSON，请重新调用（注意字符串里的引号和换行要正确转义）。"

        handlers = {
            "write_file": self._write_file,
            "edit_file": self._edit_file,
            "read_file": self._read_file,
            "delete_file": self._delete_file,
            "list_files": self._list_files,
            "build_deck": self._build_deck,
            "finish": self._finish,
            "web_search": self._web_search,
        }
        allowed = {t["function"]["name"] for t in self.tools}
        if name not in allowed:
            return f"不存在工具 {name}，可用工具：{', '.join(sorted(allowed))}"
        try:
            return await handlers[name](args)
        except ValueError as exc:
            return str(exc)
        except Exception as exc:  # 工具内部异常回传给模型，不中断任务
            logger.warning("[PPT Agent] 工具 %s 执行异常: %s", name, exc, exc_info=True)
            return f"工具执行出错：{exc}"

    # ------------------------------------------------------------------ 文件工具
    def _file(self, name: Any) -> Path:
        name = str(name or "").strip()
        if not EDITABLE_FILE_RE.match(name):
            raise ValueError("只能操作 theme.js 或 slide_01.js 这类两位编号的页面文件（不能带目录）")
        return self.workdir / name

    def _slide_files(self) -> list[str]:
        return sorted(p.name for p in self.workdir.iterdir() if SLIDE_FILE_RE.match(p.name))

    def _mark_dirty(self) -> None:
        self.dirty = True
        self.finished = False
        self.last_report = None
        self.review_digest = None
        self.review_result = None
        self.layout_warned = False

    async def _write_file(self, args: dict) -> str:
        path = self._file(args.get("path"))
        content = args.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content 不能为空")
        if len(content) > MAX_FILE_CHARS:
            raise ValueError(f"内容过长（{len(content)} 字符），单个文件请控制在 {MAX_FILE_CHARS} 字符以内，可拆成多页")
        path.write_text(content, encoding="utf-8")
        self._mark_dirty()
        return f"已写入 {path.name}（{content.count(chr(10)) + 1} 行）"

    async def _edit_file(self, args: dict) -> str:
        path = self._file(args.get("path"))
        if not path.exists():
            raise ValueError(f"{path.name} 不存在")
        old, new = args.get("old_string"), args.get("new_string")
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise ValueError("old_string 不能为空，new_string 必须是字符串")
        text = path.read_text(encoding="utf-8")
        count = text.count(old)
        if count == 0:
            raise ValueError("文件中没有找到 old_string，请先 read_file 确认原文（包括空格和缩进）")
        if count > 1:
            raise ValueError(f"old_string 在文件中出现了 {count} 次，请包含更多上下文使其唯一")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        self._mark_dirty()
        return f"已修改 {path.name}"

    async def _read_file(self, args: dict) -> str:
        path = self._file(args.get("path"))
        if not path.exists():
            raise ValueError(f"{path.name} 不存在")
        lines = path.read_text(encoding="utf-8").splitlines()
        return "\n".join(f"{i:>4}| {line}" for i, line in enumerate(lines, 1))

    async def _delete_file(self, args: dict) -> str:
        path = self._file(args.get("path"))
        if not SLIDE_FILE_RE.match(path.name):
            raise ValueError("只能删除页面文件")
        if not path.exists():
            raise ValueError(f"{path.name} 不存在")
        path.unlink()
        self._mark_dirty()
        return f"已删除 {path.name}，当前页面：{', '.join(self._slide_files()) or '无'}"

    async def _list_files(self, args: dict) -> str:
        rows = []
        theme = self.workdir / "theme.js"
        rows.append(f"theme.js（{'已创建' if theme.exists() else '未创建，将使用默认主题'}）")
        for name in self._slide_files():
            text = (self.workdir / name).read_text(encoding="utf-8")
            match = TITLE_RE.search(text)
            rows.append(f"{name}：{match.group(2) if match else '（未设置 title）'}，{len(text)} 字符")
        return "\n".join(rows)

    # ------------------------------------------------------------------ 构建与结束
    async def build(self) -> Optional[dict]:
        """在沙箱中执行检查构建，更新 last_report；没有页面时返回 None。"""
        self.last_report = None
        self.dirty = True
        if not self._slide_files():
            return None
        self.builds += 1
        output = await run_generated_script(
            js_path=self.workdir / "build.js",
            workdir=self.workdir,
            runtime_root=self.runtime,
            timeout=settings.PPT_SCRIPT_TIMEOUT,
            log_prefix="PPT build",
        )
        self.last_report = _parse_report(output)
        self.dirty = False
        return self.last_report

    async def _build_deck(self, args: dict) -> str:
        try:
            report = await self.build()
        except NodeSandboxError as exc:
            return f"构建进程异常（通常是 theme.js 有错误或页面陷入死循环）：\n{_clip(str(exc), 2000)}"
        if report is None:
            return "当前还没有任何 slide_XX.js 页面文件。"
        return _format_report(report)

    async def _finish(self, args: dict) -> str:
        if self.dirty or self.last_report is None:
            try:
                await self.build()
            except NodeSandboxError as exc:
                return f"构建失败，暂不能结束：\n{_clip(str(exc), 2000)}"
        report = self.last_report
        if not report:
            return "还没有任何页面，请先编写 slide_XX.js。"
        slides = report.get("slides") or []
        errors = [s for s in slides if s.get("error")]
        if errors:
            return "还有页面构建出错，不能结束：\n" + _format_report(report)
        if len(slides) < MIN_SLIDES:
            return f"目前只有 {len(slides)} 页，请按蓝图补全课件。"
        problem_pages = [s for s in slides if _layout_problems(s)]
        if problem_pages and not self.layout_warned:
            self.layout_warned = True
            return (
                f"仍有 {len(problem_pages)} 页存在越界、文字溢出或严重重叠。请尽量修复后重新 build_deck；"
                "如确认是有意设计，可以直接再次调用 finish。\n" + _format_report(report)
            )
        review = await self.review_content(slides)
        if not review.passed and not review.skipped:
            return (
                "审查员意见（请逐条修改，重新 build_deck 后再调用 finish）：\n"
                + "\n".join(f"- {issue}" for issue in (review.issues or ["课件内容尚未通过审查"])[:10])
            )
        self.finished = True
        return "课件已完成，内容审查服务暂不可用，请人工核对。" if review.skipped else "课件已完成。"

    async def review_content(self, slides):
        content = [{"index": s.get("index"), "title": s.get("title"), "text": s.get("text")} for s in slides]
        digest = hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        if self.review_digest != digest or self.review_result is None:
            self.review_result = await review_deck_content(slides, self.intent_dict, self.blueprint, self.llm_configs)
            self.review_digest = digest
        return self.review_result

    async def _web_search(self, args: dict) -> str:
        if self.web_searches >= MAX_WEB_SEARCHES:
            return f"已达到联网搜索次数上限（{MAX_WEB_SEARCHES} 次），请基于已有资料完成课件。"
        query = str(args.get("query") or "").strip()
        if not query:
            raise ValueError("query 不能为空")
        self.web_searches += 1
        from app.agents.tools.retrieval import agent_retrieval_toolset

        return await agent_retrieval_toolset.web_search(query)


class AgentPptGeneratorService:
    """对外接口与之前的 PPT 生成器一致：generate(...) -> GenerationManifest。"""

    def __init__(self) -> None:
        self._runtime = (BASE_DIR / settings.PPT_RUNTIME_DIR).resolve()
        self._output_root = self._runtime / "output"

    def _check_runtime(self) -> None:
        # 是否使用本引擎由 ppt_engines 按用户配置决定，这里只检查运行时
        if not (self._runtime / "node_modules" / "pptxgenjs").is_dir():
            raise AgentPptError(f"PPT 运行时依赖未安装，请在 {self._runtime} 下执行 npm ci")

    async def generate(
        self,
        intent: TeachingIntent,
        session_id: str,
        reference_summary: str = "",
        rag_context: str = "",
        blueprint: Optional[dict] = None,
        enable_web_search: bool = False,
        enable_ai_image: bool = False,
        llm_configs: Optional[dict] = None,
        progress_callback=None,
    ) -> GenerationManifest:
        self._check_runtime()
        if enable_ai_image:
            logger.info("[PPT Agent] AI 图片生成暂不支持，示意图将由 SVG 绘制")

        run_id = uuid.uuid4().hex[:8]
        safe_topic = sanitize_filename(intent.topic or "lesson", max_len=30)
        pptx_name = f"{safe_topic}_{run_id}.pptx"
        script_name = f"gen_{safe_topic}_{run_id}.js"
        # 与 output/<session_id>/ 同为两级目录，生成脚本里的 ../../pptxgenjs_helpers 相对路径在编辑时同样有效
        workdir = self._output_root / f"{session_id}_{run_id}"
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "build.js").write_text(
            'require("../../pptxgenjs_helpers/deck_runner").runFromDir(__dirname, '
            f"{{ outFile: {json.dumps('check_' + run_id + '.pptx')} }});\n",
            encoding="utf-8",
        )

        config = resolve_model_config(llm_configs, "ppt_agent", server_model=settings.PPT_AGENT_MODEL)
        model = config.model
        agent = _DeckAgent(
            workdir=workdir,
            runtime=self._runtime,
            client=create_openai_client(config.api_key, config.base_url, timeout=300),
            model=model,
            task_message=self._task_message(intent, blueprint, rag_context, reference_summary, enable_web_search),
            intent_dict=intent.model_dump(),
            blueprint=blueprint or {},
            llm_configs=llm_configs,
            enable_web_search=enable_web_search,
            deadline=time.monotonic() + settings.PPT_AGENT_TIMEOUT,
            progress_callback=progress_callback,
        )
        started = time.monotonic()
        logger.info("[PPT Agent] 开始生成 | session=%s | model=%s | workdir=%s", session_id, model, workdir.name)
        try:
            await agent.run()
            if progress_callback:
                await progress_callback("正在完成 PPT 最终构建")
            manifest = await self._finalize(agent, workdir, script_name, pptx_name, session_id)
            logger.info(
                "[PPT Agent] 完成 | finished=%s | steps=%d | builds=%d | tokens=%s | %.0fs | %s",
                agent.finished, agent.steps, agent.builds, agent.tokens, time.monotonic() - started, pptx_name,
            )
            return manifest
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    @staticmethod
    def _task_message(
        intent: TeachingIntent,
        blueprint: Optional[dict],
        rag_context: str,
        reference_summary: str,
        enable_web_search: bool,
    ) -> str:
        extra = []
        if enable_web_search:
            extra.append(f"可以调用 web_search 联网搜索补充权威资料（最多 {MAX_WEB_SEARCHES} 次），把准确信息融入页面。")
        if "【修改意见】" in (intent.additional_notes or ""):
            extra.append("注意：教学需求的 additional_notes 中包含老师的修改意见，新课件必须体现这些修改。")
        extra.append(
            "现在开始：先用几句话列出整份课件的页面规划，然后本次回复只写 theme.js、slide_01.js 和 slide_02.js，"
            "其余页面在后续回复中每次写 2–3 页。"
        )
        return load_prompt_section("generators.agent_ppt.task").format(
            intent_json=json.dumps(intent.model_dump(), ensure_ascii=False, indent=1),
            blueprint_json=json.dumps(blueprint, ensure_ascii=False, indent=1) if blueprint else "（无蓝图，请根据教学需求自行设计课件结构）",
            rag_context=_clip(rag_context, MAX_CONTEXT_CHARS) or "无",
            reference_summary=_clip(reference_summary, MAX_CONTEXT_CHARS) or "无",
            extra_instructions="\n".join(extra),
        )

    async def _finalize(
        self, agent: _DeckAgent, workdir: Path, script_name: str, pptx_name: str, session_id: str
    ) -> GenerationManifest:
        """把通过检查的页面内联成一个独立脚本，正式构建并移动到输出目录。"""
        if not agent.finished:
            logger.warning("[PPT Agent] 未正常结束，使用当前已完成的页面")
        if agent.dirty or agent.last_report is None:
            try:
                await agent.build()
            except NodeSandboxError as exc:
                raise AgentPptError(f"最终检查构建失败: {exc}") from exc
        report = agent.last_report
        if not report:
            raise AgentPptError("Agent 没有产出任何页面")

        good = [s["file"] for s in report["slides"] if not s.get("error")]
        dropped = [s["file"] for s in report["slides"] if s.get("error")]
        if dropped:
            logger.warning("[PPT Agent] 以下页面构建失败，已从最终课件中移除: %s", dropped)
        if len(good) < MIN_SLIDES:
            raise AgentPptError(f"可用页面只有 {len(good)} 页，放弃 Agent 结果")

        theme_path = workdir / "theme.js"
        theme_code = theme_path.read_text(encoding="utf-8") if theme_path.exists() else "module.exports = {};"
        parts = [
            "// 由墨宝 Agent PPT 引擎生成：主题与各页模块已内联，可直接用 node 运行",
            'const { buildDeck } = require("../../pptxgenjs_helpers/deck_runner");',
            f"const theme = {_module_expr(theme_code)};",
            "const slides = [",
        ]
        for name in good:
            code = (workdir / name).read_text(encoding="utf-8")
            parts.append(f"// ===== {name} =====\n{{ file: {json.dumps(name)}, mod: {_module_expr(code)} }},")
        parts.append("];")
        parts.append(
            f"buildDeck({{ theme, slides, outFile: {json.dumps(pptx_name)}, strict: true }})"
            ".catch((err) => { console.error(err); process.exitCode = 1; });"
        )
        script_path = workdir / script_name
        script_path.write_text("\n".join(parts) + "\n", encoding="utf-8")

        try:
            output = await run_generated_script(
                js_path=script_path,
                workdir=workdir,
                runtime_root=self._runtime,
                timeout=settings.PPT_SCRIPT_TIMEOUT,
                log_prefix="PPT final",
            )
        except NodeSandboxError as exc:
            raise AgentPptError(f"最终构建失败: {exc}") from exc
        final_report = _parse_report(output)
        final_slides = final_report.get("slides") or []
        if len(final_slides) < MIN_SLIDES or any(slide.get("error") for slide in final_slides):
            raise AgentPptError("最终构建报告缺少完整、可用的页面")
        if agent.progress_callback:
            await agent.progress_callback("正在核对最终课件内容")
        review = await agent.review_content(final_slides)
        if not review.passed and not review.skipped:
            raise AgentPptError("最终课件内容审查未通过：" + "；".join(review.issues or ["请检查教学内容"]))
        pptx_path = workdir / pptx_name
        if not pptx_path.exists():
            raise AgentPptError("最终构建没有生成 PPTX 文件")

        final_dir = Path(settings.OUTPUT_DIR) / session_id
        final_dir.mkdir(parents=True, exist_ok=True)
        final_pptx = final_dir / pptx_name
        final_script = final_dir / script_name
        shutil.move(str(pptx_path), str(final_pptx))
        shutil.move(str(script_path), str(final_script))

        slides_meta = []
        for s in final_report.get("slides") or []:
            texts = s.get("text") or []
            title = s.get("title") or (texts[0] if texts else "")
            slides_meta.append({
                "slide_number": s["index"],
                "layout": "agent",
                "title": title,
                "content": [t for t in texts if t != title][:8],
                "notes": s.get("notes") or "",
                "image_prompt": "",
            })
        metadata = {
            "title": final_report.get("deckTitle") or "",
            "engine": "agent",
            "slides": slides_meta,
            "quality": {
                "review": {
                    "status": "skipped" if review.skipped else "passed",
                    "issues": review.issues,
                },
                "layout_issue_count": sum(_layout_problems(slide) for slide in final_slides),
                "dropped_pages": dropped,
            },
        }
        return GenerationManifest(
            primary=str(final_pptx),
            kind="ppt",
            assets={"script": [str(final_script)]},
            metadata=metadata,
        )


agent_ppt_generator_service = AgentPptGeneratorService()
