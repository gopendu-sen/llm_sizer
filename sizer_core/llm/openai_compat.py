from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List
from urllib.parse import urlparse, urlunparse

import requests


def _normalize_endpoint(endpoint: str, kind: str) -> str:
    default_paths = {
        "chat": "/v1/chat/completions",
        "embeddings": "/v1/embeddings",
    }
    if kind not in default_paths:
        raise ValueError(f"Unsupported endpoint kind: {kind}")
    raw = (endpoint or "").strip()
    if not raw:
        raise ValueError(f"Missing endpoint for {kind} client")
    if "://" not in raw:
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    path = (parsed.path or "").rstrip("/")
    if path in {"", "/v1"}:
        path = default_paths[kind]
    return urlunparse((parsed.scheme, parsed.netloc, path, parsed.params, parsed.query, parsed.fragment))


def _extract_message_content(data: Dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        raise ValueError("Chat response missing `choices`.")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return json.dumps(content, ensure_ascii=False)
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                txt = item.get("text")
                if txt is None and isinstance(item.get("content"), str):
                    txt = item["content"]
                if txt is not None:
                    parts.append(str(txt))
        return "\n".join(parts).strip()
    legacy_text = choices[0].get("text")
    if isinstance(legacy_text, str):
        return legacy_text
    raise ValueError("Chat response content is not parseable.")

class OpenAICompatChatClient:
    def __init__(self, endpoint: str, model: str, api_key_env: str = "LLM_API_KEY", timeout_s: int = 120):
        self.endpoint = _normalize_endpoint(endpoint, "chat")
        self.model = model
        self.api_key = os.getenv(api_key_env, "")
        self.timeout_s = timeout_s

    def chat_json(self, system: str, user: str, temperature: float = 0.2, max_tokens: int = 900) -> Dict[str, Any]:
        headers = {"Content-Type":"application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "messages": [{"role":"system","content":system},{"role":"user","content":user}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        r = requests.post(self.endpoint, headers=headers, json=payload, timeout=self.timeout_s)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict) and "choices" not in data:
            # Accept direct-json chat backends that already return structured objects.
            return data
        content = _extract_message_content(data)
        try:
            return json.loads(content)
        except Exception:
            m = re.search(r"\{[\s\S]*\}", content.strip())
            if m:
                return json.loads(m.group(0))
            raise ValueError(f"LLM did not return valid JSON. Content starts: {content[:400]}")

class OpenAICompatEmbeddingsClient:
    def __init__(self, endpoint: str, model: str, api_key_env: str = "EMBED_API_KEY", timeout_s: int = 60):
        self.endpoint = _normalize_endpoint(endpoint, "embeddings")
        self.model = model
        self.api_key = os.getenv(api_key_env, "")
        self.timeout_s = timeout_s

    def embed(self, texts: List[str]) -> List[List[float]]:
        headers = {"Content-Type":"application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {"model": self.model, "input": texts}
        r = requests.post(self.endpoint, headers=headers, json=payload, timeout=self.timeout_s)
        r.raise_for_status()
        data = r.json()
        if isinstance(data, dict) and "data" in data:
            rows = data["data"] or []
            if rows and isinstance(rows[0], dict) and "index" in rows[0]:
                rows = sorted(rows, key=lambda x: x.get("index", 0))
            return [d["embedding"] for d in rows]
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and "embedding" in data:
            return [data["embedding"]]
        raise ValueError("Embeddings response is not parseable.")
