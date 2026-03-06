from __future__ import annotations
from typing import Any, Dict
import re

_pattern = re.compile(r"\{\{\s*([a-zA-Z0-9_\.]+)\s*\}\}")

def render_template(template_text: str, data: Dict[str, Any]) -> str:
    def repl(m):
        key = m.group(1)
        cur = data
        for part in key.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return ""
        if isinstance(cur, (list, dict)):
            return str(cur)
        return "" if cur is None else str(cur)
    return _pattern.sub(repl, template_text)
