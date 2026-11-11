"""在受限环境中执行大模型（Agent PPT 引擎 / 对话修改）生成的 Node.js 脚本。

生成的 PPT 脚本内容最终受用户输入影响（修改意见、上传文档、RAG 内容都会进入 prompt），
因此绝不能以后端进程的完整权限直接 `node xxx.js`。这里统一做三件事：

1. 启用 Node.js 权限模型（Node >= 22 用 ``--permission``，Node 20 用 ``--experimental-permission``）：
   - 只允许读取 pptxgenjs 运行时（node_modules / helpers / package.json）和本会话工作目录；
   - 只允许写入本会话工作目录；
   - 默认禁止子进程、worker、原生插件、WASI；Node >= 25 还会禁止网络。
2. 使用最小化的环境变量，不把后端进程里的密钥传给脚本。
3. 真正生效的超时（超时即终止进程）。

低于 Node 20 的版本没有权限模型，此时拒绝执行生成脚本（调用方会回退到 python-pptx）。
Node 20–24 的权限模型不限制网络，默认同样拒绝，除非显式开启 PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION。

注意：Node.js 官方说明权限模型是防止可信代码误操作的“安全带”，不能抵御恶意代码。
公网部署时仍应把 Worker 放进容器 / 低权限账号，并限制其出站网络。
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from app.config import settings
from app.services.managed_process import run_process
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional

logger = logging.getLogger(__name__)

# 允许透传给 Node 子进程的环境变量（其余一律丢弃）
_NODE_ENV_ALLOWLIST = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "COMSPEC",
    "LANG",
    "LC_ALL",
    "TZ",
)

_MAX_OUTPUT_CHARS = 20000


class NodeSandboxError(RuntimeError):
    """生成脚本无法在沙箱中执行（缺少 node、版本过低、执行失败或超时）。"""


@lru_cache(maxsize=1)
def _node_binary() -> Optional[str]:
    return shutil.which("node")


@lru_cache(maxsize=1)
def _node_major_version() -> int:
    node_bin = _node_binary()
    if not node_bin:
        return 0
    try:
        out = subprocess.run(
            [node_bin, "--version"], capture_output=True, text=True, timeout=15
        ).stdout.strip()
    except Exception:  # pragma: no cover - 环境问题
        return 0
    match = re.match(r"v(\d+)", out)
    return int(match.group(1)) if match else 0


def node_policy_problem(major: int) -> Optional[str]:
    """当前 Node 版本按安全策略不能执行生成脚本时返回原因。"""
    if major < 20:
        return f"Node.js v{major} 不支持权限模型，需要 Node.js >= 20（推荐 >= 25）"
    if major < 25 and not settings.PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION:
        return (
            f"Node.js v{major} 的权限模型不限制网络访问，默认拒绝执行生成脚本；"
            "请升级到 Node.js >= 25，或在可信环境中开启 PPT_ALLOW_NODE_WITHOUT_NET_PERMISSION"
        )
    return None


def _permission_flag(major: int) -> str:
    problem = node_policy_problem(major)
    if problem:
        raise NodeSandboxError(problem)
    if major >= 22:
        return "--permission"
    if major >= 20:
        return "--experimental-permission"
    raise NodeSandboxError(
        f"Node.js v{major} 不支持权限模型，出于安全考虑拒绝执行生成的脚本（需要 Node.js >= 20，推荐 >= 25）"
    )


def build_minimal_env(extra_allow: Iterable[str] = ()) -> dict[str, str]:
    """只保留运行所需的环境变量，避免把数据库地址、JWT 密钥、各类 API Key 泄露给子进程。"""
    allow = {name.upper() for name in (*_NODE_ENV_ALLOWLIST, *extra_allow)}
    env = {k: v for k, v in os.environ.items() if k.upper() in allow}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _build_command(js_path: Path, runtime_root: Path, workdir: Path) -> list[str]:
    node_bin = _node_binary()
    if not node_bin:
        raise NodeSandboxError("node CLI was not found in PATH")

    major = _node_major_version()
    command = [node_bin, _permission_flag(major), f"--max-old-space-size={settings.PPT_SCRIPT_MAX_MEMORY_MB}"]
    if major < 25:
        logger.warning(
            "Node.js v%s 的权限模型不限制网络访问，生成脚本仍可发起网络请求；建议升级到 Node.js >= 25",
            major,
        )

    readable = [
        runtime_root / "node_modules",
        runtime_root / "pptxgenjs_helpers",
        runtime_root / "package.json",
        workdir,
    ]
    for path in readable:
        command.append(f"--allow-fs-read={path}")
    command.append(f"--allow-fs-write={workdir}")
    command.append(str(js_path))
    return command


async def run_generated_script(
    js_path: Path,
    workdir: Path,
    runtime_root: Path,
    timeout: int,
    log_prefix: str = "Node",
) -> str:
    """在沙箱中执行生成的脚本，返回合并后的输出；失败或超时抛出 NodeSandboxError。"""
    js_path = js_path.resolve()
    workdir = workdir.resolve()
    runtime_root = runtime_root.resolve()

    if workdir not in js_path.parents:
        raise NodeSandboxError(f"拒绝执行工作目录之外的脚本: {js_path}")

    command = _build_command(js_path, runtime_root, workdir)

    try:
        completed = await run_process(command, cwd=workdir, env=build_minimal_env(), timeout=timeout)
        returncode, output = completed.returncode, completed.stdout or ""
    except subprocess.TimeoutExpired as exc:
        returncode, output = -1, (exc.output or "") + f"\n[TIMEOUT] Node.js timeout after {timeout}s"
    for line in output.splitlines():
        if line.strip():
            # 构建报告等单行很长，日志只保留开头
            logger.info("[%s] %s", log_prefix, line if len(line) <= 500 else line[:500] + " …")

    if returncode != 0:
        logger.error("%s script failed (exit=%s).", log_prefix, returncode)
        raise NodeSandboxError(
            f"Node.js execution failed:\n[Output]\n{output[-_MAX_OUTPUT_CHARS:]}"
        )
    return output
