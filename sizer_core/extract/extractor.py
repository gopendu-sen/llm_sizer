from __future__ import annotations
from typing import Any, Dict
from pathlib import Path
from ..utils.text import clean_text, parse_star_fields, extract_platforms
from ..utils.template import render_template
from ..llm.openai_compat import OpenAICompatChatClient
from ..utils.cache import DiskCache

def deterministic_extract(raw_text: str) -> Dict[str, Any]:
    raw_text = clean_text(raw_text)
    fields = parse_star_fields(raw_text)
    req_name = raw_text.splitlines()[0].strip() if raw_text.splitlines() else None

    def get(k): return fields.get(k, None)

    platforms = extract_platforms(get("platforms_impacted") or "")

    return {
        "request_name": req_name,
        "request_type": get("request_type"),
        "request_description": get("request_description"),
        "mainframe_affected": get("mainframe_affected"),
        "channel": get("channel"),
        "group": get("group"),
        "sponsoring_organization": get("sponsoring_organization"),
        "journey_vertical": get("journey/vertical_(cdt)") or get("journev/vertical_(cdt)") or get("journey_vertical_(cdt)") or get("journey_vertical"),
        "country": get("country"),
        "funding": get("funding"),
        "roadmap_plan": get("roadmap_plan"),
        "roadmap_priority": get("roadmap_priority") or get("roadmap_prioritized"),
        "problem_statement": get("problem_statement"),
        "expected_scope_auth": get("expected_scope_of_work_for_customer_authentication") or get("expected_scope_auth"),
        "impact_of_not_doing": get("impact_of_not_doing"),
        "platforms_impacted": platforms,
        "benefits": get("benefits"),
        "financial_benefits": get("customer_experience_-_financial_benefits") or get("operational_benefit_or_revenue_generation_-_financial_benefits") or get("financial_benefits"),
        "okrs": [x.strip() for x in (get("next_evolution_of_work_-_okr(s)_applicable") or get("okr(s)_applicable") or "").split(",") if x.strip()],
        "estimated_customers_impacted": get("estimated_customers_impacted"),
        "estimated_employees_impacted": get("estimated_employees_impacted"),
    }

class IntakeExtractor:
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

    def extract(self, raw_text: str) -> Dict[str, Any]:
        det = deterministic_extract(raw_text)
        needs_llm = (det.get("request_description") is None) or (det.get("request_type") is None)
        if not needs_llm:
            return det

        key = f"extract::{raw_text}"
        if self.cache:
            hit = self.cache.get(key)
            if hit:
                return hit

        user = render_template(self.user_tmpl, {"RAW_TEXT": raw_text})
        out = self.llm.chat_json(
            self.system,
            user,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

        merged = {**out, **{k:v for k,v in det.items() if v not in (None, [], "")}}
        if self.cache:
            self.cache.set(key, merged)
        return merged
