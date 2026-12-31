import re
import logging
from typing import List, Tuple

logger = logging.getLogger(__name__)

# 标记必须独占一行：代码里的 "// ===== slide_01.js =====" 之类注释不算；模型偶尔会少写或多写几个符号
_BLOCK_RE = re.compile(
    r"^[ \t]*<{2,}[ \t]*\n(?P<old>.*?)\n[ \t]*={3,}[ \t]*\n(?P<new>.*?)^[ \t]*>{2,}[ \t]*$",
    re.DOTALL | re.MULTILINE,
)


class PatchError(Exception):
    pass

def apply_blocks(source_code: str, blocks_text: str) -> str:
    """
    Apply a series of search/replace blocks to the source code.
    Format expected:
    <<<<
    original text
    ====
    replacement text
    >>>>
    """
    blocks = list(_BLOCK_RE.finditer(blocks_text.replace("\r\n", "\n")))
    if not blocks:
        if re.search(r"^[ \t]*(<{2,}|>{2,})[ \t]*$", blocks_text, re.MULTILINE):
            raise PatchError("Malformed search/replace blocks in LLM output.")
        # Check if it looks like code
        if blocks_text.strip().startswith("```") and blocks_text.strip().endswith("```"):
            lines = blocks_text.strip().split("\n")
            if len(lines) > 2:
                return "\n".join(lines[1:-1])
        elif "const pptx" in blocks_text or "let pptx" in blocks_text:
            return blocks_text
            
        raise PatchError("No valid search/replace blocks found in LLM output.")
        
    new_code = source_code
    applied_count = 0

    for block in blocks:
        original_text = block["old"].strip("\r\n")
        replacement_text = block["new"].strip("\r\n")

        if not original_text:
            continue
            
        if original_text in new_code:
            new_code = new_code.replace(original_text, replacement_text, 1)
            applied_count += 1
        else:
            logger.warning(f"Could not find exact match for block:\n{original_text[:100]}...")
            
    if applied_count == 0:
        raise PatchError("None of the search blocks matched the original file.")
        
    return new_code

