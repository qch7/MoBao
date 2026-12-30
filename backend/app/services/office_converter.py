"""用 LibreOffice 转换 Office 文件（PPT 转 PDF 预览、.ppt 转 .pptx）。"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def resolve_soffice_path() -> str | None:
    configured = os.getenv("SOFFICE_PATH")
    if configured and os.path.exists(configured):
        return configured
    discovered = shutil.which("soffice") or shutil.which("soffice.exe") or shutil.which("soffice.com")
    if discovered:
        return discovered
    windows_default = Path(r"C:\Program Files\LibreOffice\program\soffice.com")
    return str(windows_default) if windows_default.exists() else None


def convert_office_file(source: str | Path, target: str | Path) -> str:
    """把 source 转成 target 扩展名对应的格式并写到 target。阻塞调用，请放到线程中执行。"""
    source, target = Path(source), Path(target)
    soffice = resolve_soffice_path()
    if not soffice:
        raise RuntimeError("LibreOffice 未安装或未配置 SOFFICE_PATH，无法转换文件")
    if not source.exists():
        raise FileNotFoundError(f"源文件不存在: {source}")

    extension = target.suffix.lstrip(".")
    with tempfile.TemporaryDirectory(prefix="mobao-convert-") as temp_dir:
        completed = subprocess.run(
            [soffice, "--headless", "--convert-to", extension, "--outdir", temp_dir, str(source)],
            capture_output=True, text=True, check=False, timeout=120,
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or completed.stdout.strip() or "unknown error"
            raise RuntimeError(f"LibreOffice 转换失败: {detail}")
        generated = Path(temp_dir) / f"{source.stem}.{extension}"
        if not generated.exists():
            raise RuntimeError(f"LibreOffice 转换已执行，但未找到输出的 {extension.upper()} 文件")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.unlink(missing_ok=True)
        shutil.move(str(generated), str(target))
    return str(target)
