from __future__ import annotations
from typing import Any, Dict, List
from pathlib import Path
from ..utils.template import render_template
from ..llm.openai_compat import OpenAICompatEmbeddingsClient
from ..store.chroma_store import ChromaVectorStore

class MultiViewIndexer:
    def __init__(self, embeddings: OpenAICompatEmbeddingsClient, store: ChromaVectorStore, base_dir: str):
        self.embeddings = embeddings
        self.store = store
        self.base_dir = Path(base_dir)

    def _load_template(self, template_path: str) -> str:
        return (self.base_dir / template_path).read_text(encoding="utf-8")

    def upsert_record(self, record_id: str, request_json: Dict[str, Any], label_size: str, rubric_features: Dict[str, Any], views: List[Dict[str, str]]):
        ids, docs, metas = [], [], []
        for v in views:
            name = v["name"]
            tmpl = self._load_template(v["template"])
            data = dict(request_json)
            data["rubric_features"] = rubric_features
            rendered = render_template(tmpl, data).strip()
            ids.append(f"{record_id}::{name}")
            docs.append(rendered)
            metas.append({"record_id": record_id, "view": name, "label_size": label_size})

        embs = self.embeddings.embed(docs)
        self.store.upsert(ids=ids, embeddings=embs, documents=docs, metadatas=metas)
