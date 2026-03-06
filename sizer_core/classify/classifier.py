from __future__ import annotations
from typing import Any, Dict, List
import json
from pathlib import Path
from collections import Counter
from ..llm.openai_compat import OpenAICompatChatClient
from ..utils.template import render_template
from ..utils.cache import DiskCache
from ..rubric.render import load_rubric_yaml, render_rubric_markdown

def normalize_probs(p: Dict[str, float]) -> Dict[str, float]:
    s = sum(float(v) for v in p.values())
    return {k: (float(v)/s if s > 0 else float(v)) for k,v in p.items()}

class LLMClassifier:
    def __init__(
        self,
        llm: OpenAICompatChatClient,
        system_prompt_path: str,
        user_template_path: str,
        rubric_snippet_path: str,
        cache: DiskCache | None = None,
    ):
        self.llm = llm
        self.cache = cache
        self._rubric_yaml_path: str | None = None
        self.system = Path(system_prompt_path).read_text(encoding="utf-8")
        self.user_tmpl = Path(user_template_path).read_text(encoding="utf-8")
        try:
            self.rubric = Path(rubric_snippet_path).read_text(encoding="utf-8")
        except Exception:
            self.rubric = ""

    def set_rubric_yaml(self, yaml_path: str) -> None:
        self._rubric_yaml_path = yaml_path
        try:
            y = load_rubric_yaml(yaml_path)
            rendered = render_rubric_markdown(y)
            if rendered:
                self.rubric = rendered
        except Exception:
            # Keep current fallback rubric if YAML is missing or invalid.
            pass

    def _render_examples(self, examples: List[Dict[str, Any]]) -> str:
        lines = []
        for ex in examples:
            rid = ex.get("record_id", "")
            size = ex.get("label_size", "")
            desc = ex.get("short_description", "") or ""
            signals = ex.get("signals", []) or []
            if rid:
                header = f"- Example {rid} | Size: {size}"
            else:
                header = f"- Size: {size}"
            lines.append(f"{header}\n  Desc: {desc}\n  Signals: {', '.join(signals[:3])}")
        return "\n".join(lines)

    def classify(
        self,
        pack_id: str,
        new_json: Dict[str, Any],
        examples: List[Dict[str, Any]],
        temperature: float,
        max_tokens: int,
    ) -> Dict[str, Any]:
        key = (
            f"classify::{pack_id}::{json.dumps(new_json, sort_keys=True)}::"
            f"{json.dumps(examples, sort_keys=True)}::{temperature}::{max_tokens}"
        )
        if self.cache:
            hit = self.cache.get(key)
            if hit:
                return hit
        user = render_template(self.user_tmpl, {
            "RUBRIC": self.rubric,
            "NEW_JSON": json.dumps(new_json, ensure_ascii=False, indent=2),
            "EXAMPLES": self._render_examples(examples),
        })
        out = self.llm.chat_json(self.system, user, temperature=temperature, max_tokens=max_tokens)
        if isinstance(out.get("probabilities"), dict):
            out["probabilities"] = normalize_probs(out["probabilities"])
        if self.cache:
            self.cache.set(key, out)
        return out

def ensemble_results(results: List[Dict[str, Any]], weights: Dict[str, float] | None = None) -> Dict[str, Any]:
    weights = weights or {}
    keys = set()
    for r in results:
        keys |= set((r.get("probabilities") or {}).keys())
    probs = {k: 0.0 for k in keys}
    total_w = 0.0
    for r in results:
        pid = r.get("_pack_id","")
        w = float(weights.get(pid, 1.0))
        total_w += w
        rp = r.get("probabilities") or {}
        for k in probs:
            probs[k] += w * float(rp.get(k, 0.0))
    if total_w > 0:
        probs = {k: v/total_w for k,v in probs.items()}
    ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)
    top1 = ranked[0] if ranked else ("MANUAL", 0.0)
    top2 = ranked[1] if len(ranked) > 1 else ("", 0.0)
    tops = []
    for r in results:
        rp = r.get("probabilities") or {}
        if rp:
            tops.append(max(rp.items(), key=lambda x: x[1])[0])
        else:
            tops.append(r.get("predicted_size",""))
    agree = Counter(tops).most_common(1)[0][1] if tops else 0
    any_oos = any(bool(r.get("out_of_scope")) for r in results)
    return {
        "probabilities": probs,
        "top1": {"size": top1[0], "prob": float(top1[1])},
        "top2": {"size": top2[0], "prob": float(top2[1])},
        "agreement": agree,
        "any_out_of_scope": any_oos,
    }
