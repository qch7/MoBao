import re
import logging
from typing import List, Tuple

logger = logging.getLogger(__name__)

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
    if str("====") not in blocks_text and str("<<<<") not in blocks_text and str(">>>>") not in blocks_text:
        # Check if it looks like code
        if blocks_text.strip().startswith("```") and blocks_text.strip().endswith("```"):
            lines = blocks_text.strip().split("\n")
            if len(lines) > 2:
                return "\n".join(lines[1:-1])
        elif "const pptx" in blocks_text or "let pptx" in blocks_text:
            return blocks_text
            
        raise PatchError("No valid search/replace blocks found in LLM output.")
        
    parts = blocks_text.split("<<<<")
    
    new_code = source_code
    applied_count = 0
    
    for block in parts[1:]: # Skip text before the first <<<<
        if "====" not in block or ">>>>" not in block:
            continue
            
        try:
            original_part, rest = block.split("====", 1)
            replacement_part, _ = rest.split(">>>>", 1)
        except ValueError:
            continue
            
        original_text = original_part.strip("\r\n")
        replacement_text = replacement_part.strip("\r\n")
        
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

