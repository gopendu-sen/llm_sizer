from __future__ import annotations
import re
from typing import Dict, List

def clean_text(s: str) -> str:
    s = s.replace("\r\n","\n").replace("\r","\n")
    s = re.sub(r"\n{3,}","\n\n", s)
    return s.strip()

def parse_star_fields(raw: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        m = re.match(r"^\*([^*]+)\*\s*:\s*(.*)$", line)
        if m:
            key = m.group(1).strip().lower().replace(" ", "_")
            out[key] = m.group(2).strip()
    return out

def extract_platforms(val: str) -> List[str]:
    if not val:
        return []
    parts = re.split(r"[,;]", val)
    return [p.strip() for p in parts if p.strip()]
