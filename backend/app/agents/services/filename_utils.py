"""文件名安全化工具"""
import re

_ILLEGAL_RE = re.compile(r'[\\/:*?"<>|]')


def sanitize_filename(name: str, max_len: int = 60) -> str:
    """将任意字符串转化为安全的文件名。

    - 替换 Windows 非法字符为下划线
    - 去除首尾空格和点号
    - 截断到 max_len 长度
    - 空字符串降级为 'untitled'
    """
    name = _ILLEGAL_RE.sub("_", name).strip(". ")
    name = name.replace("\n", " ").replace("\r", "")
    return name[:max_len] if name else "untitled"
