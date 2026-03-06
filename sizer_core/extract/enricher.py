from __future__ import annotations
from typing import Any, Dict
import json
from pathlib import Path
from ..utils.template import render_template
from ..llm.openai_compat import OpenAICompatChatClient
from ..utils.cache import DiskCache

class IntakeEnricher:
    def __init__(
        self,
        llm: OpenAICompatChatClient,
        system_prompt_path: str,
        user_template_path: str,
        temperature: float,
        max_tokens: int,
        cache: DiskCache | None = None,
    ):
        self.llm = llm
        self.cache = cache
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.system = Path(system_prompt_path).read_text(encoding="utf-8")
        self.user_tmpl = Path(user_template_path).read_text(encoding="utf-8")

    def enrich(self, request_json: Dict[str, Any]) -> Dict[str, Any]:
        key = f"enrich::{json.dumps(request_json, sort_keys=True, ensure_ascii=False)}"
        if self.cache:
            hit = self.cache.get(key)
            if hit:
                return hit
        user = render_template(self.user_tmpl, {"REQUEST_JSON": json.dumps(request_json, ensure_ascii=False, indent=2)})
        out = self.llm.chat_json(
            self.system,
            user,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        if self.cache:
            self.cache.set(key, out)
        return out
