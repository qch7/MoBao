"""
跨平台依赖探测 —— 检查 PATH 中是否有 yt-dlp / ffmpeg。

用法:
    python check_deps.py
    python check_deps.py --json
"""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys


REQUIRED = ["yt-dlp", "ffmpeg"]


def detect() -> dict:
    missing = [name for name in REQUIRED if shutil.which(name) is None]
    plat = platform.system().lower()
    hint = _install_hint(plat, missing)
    return {
        "platform": plat,
        "required": REQUIRED,
        "missing": missing,
        "ok": len(missing) == 0,
        "hint_for_platform": hint,
    }


def _install_hint(plat: str, missing: list[str]) -> str:
    if not missing:
        return ""
    if plat == "windows":
        lines = ["Windows 环境下请手动安装缺失依赖:"]
        for name in missing:
            if name == "yt-dlp":
                lines.append("  winget install yt-dlp.yt-dlp    # 或: pip install -U yt-dlp")
            elif name == "ffmpeg":
                lines.append("  winget install Gyan.FFmpeg")
        return "\n".join(lines)
    if plat == "darwin":
        lines = ["macOS 环境下可用 brew 安装:"]
        for name in missing:
            if name == "ffmpeg":
                lines.append("  brew install ffmpeg")
            elif name == "yt-dlp":
                lines.append("  brew install yt-dlp")
        return "\n".join(lines)
    return (
        "Linux 环境请使用系统包管理器安装依赖:\n"
        "  apt install ffmpeg     # Debian/Ubuntu\n"
        "  dnf install ffmpeg     # Fedora\n"
        "  pip install -U yt-dlp"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    info = detect()
    if args.json:
        print(json.dumps(info, ensure_ascii=False))
    else:
        if info["ok"]:
            print("All dependencies are available.")
        else:
            print(f"Missing: {', '.join(info['missing'])}")
            print(info["hint_for_platform"])
    return 0 if info["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
