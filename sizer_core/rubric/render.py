from __future__ import annotations
from pathlib import Path
from typing import Any, Dict
import yaml

def load_rubric_yaml(path: str) -> Dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    return data or {}

def render_rubric_markdown(rubric_yaml: Dict[str, Any]) -> str:
    r = (rubric_yaml or {}).get("rubric", {})
    title = r.get("title", "T-Shirt Sizing Rubric")
    lines = [f"## {title}", ""]
    for s in r.get("sizes", []):
        size = s.get("size")
        summary = s.get("summary", "")
        if size:
            lines.append(f"- **{size}**: {summary}".strip())
        work = s.get("typical_work") or []
        for w in work[:5]:
            lines.append(f"  - {w}")
    oos = r.get("out_of_scope", {})
    if oos:
        sizes = ", ".join(oos.get("sizes", []))
        route = oos.get("route_to", "MANUAL")
        reason = oos.get("reason", "")
        lines += ["", f"- **Out of scope** ({sizes}) → `{route}`. {reason}".strip()]
    manual = r.get("manual_bucket", {})
    if manual:
        lines += ["", f"- **{manual.get('size','MANUAL')}**: {manual.get('summary','')}".strip()]
    return "\n".join(lines).strip()
