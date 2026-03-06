from __future__ import annotations
from threading import RLock
from typing import Any, Dict
import csv
import io
import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from pathlib import Path

from ..config.load import apply_overrides, default_config_path, default_secrets_path, load_config
from ..pipeline import RequestSizer
from ..utils.paths import infer_base_dir

class PredictRequest(BaseModel):
    raw_text: str = Field(..., description="Raw intake request text")

class IngestRequest(BaseModel):
    record_id: str
    raw_text: str
    label_size: str

class RubricUpdateRequest(BaseModel):
    yaml_text: str = Field(..., description="Full rubric YAML content")
    validate_only: bool = Field(default=False, description="Validate only, do not persist changes")

class AppState:
    def __init__(
        self,
        config_path: str,
        secrets_path: str | None,
        base_dir: str | None,
        chroma_dir: str | None,
        collection: str | None,
        llm_endpoint: str | None,
        llm_model: str | None,
        embeddings_endpoint: str | None,
        embeddings_model: str | None,
        cache_dir: str | None,
        cache_enabled: bool | None,
    ):
        self._lock = RLock()
        self.config_path = config_path
        self.secrets_path = secrets_path
        self.base_dir = infer_base_dir(config_path, base_dir)
        self.cfg = load_config(config_path, secrets_path)
        self.cfg = apply_overrides(
            self.cfg,
            chroma_dir=chroma_dir,
            collection=collection,
            llm_endpoint=llm_endpoint,
            llm_model=llm_model,
            embeddings_endpoint=embeddings_endpoint,
            embeddings_model=embeddings_model,
            cache_dir=cache_dir,
            cache_enabled=cache_enabled,
        )
        self.sizer = RequestSizer(self.cfg, base_dir=self.base_dir)

    def _rubric_path(self) -> Path:
        p = Path(self.cfg.tshirt_sizer.prompts.rubric_yaml_path).expanduser()
        if p.is_absolute():
            return p
        return (Path(self.base_dir) / p).resolve()

    def config_dump(self) -> Dict[str, Any]:
        return self.cfg.model_dump()

    def vector_store_status(self) -> Dict[str, Any]:
        return {
            "collection": self.sizer.collection_name,
            "count": self.sizer.vector_store_count(),
            "chroma_dir": self.cfg.tshirt_sizer.storage.chroma_dir,
        }

    @staticmethod
    def _parse_csv_rows(csv_text: str) -> tuple[list[tuple[str, str, str]], int]:
        reader = csv.DictReader(io.StringIO(csv_text))
        required = {"record_id", "raw_text", "label_size"}
        if reader.fieldnames is None:
            raise ValueError("CSV is empty or missing header row.")
        missing = sorted([c for c in required if c not in reader.fieldnames])
        if missing:
            raise ValueError(f"CSV missing required columns: {', '.join(missing)}")

        rows: list[tuple[str, str, str]] = []
        skipped = 0
        for line_no, row in enumerate(reader, start=2):
            record_id = str(row.get("record_id", "")).strip()
            raw_text = str(row.get("raw_text", "")).strip()
            label_size = str(row.get("label_size", "")).strip()
            if not (record_id and raw_text and label_size):
                skipped += 1
                continue
            rows.append((record_id, raw_text, label_size))
        if not rows:
            raise ValueError("CSV has no valid rows with record_id/raw_text/label_size.")
        return rows, skipped

    def ingest_csv(self, csv_text: str, *, reset_store: bool = False) -> Dict[str, Any]:
        rows, skipped = self._parse_csv_rows(csv_text)
        with self._lock:
            if reset_store:
                self.sizer.reset_vector_store()
            for record_id, raw_text, label_size in rows:
                self.sizer.ingest_record(record_id, raw_text, label_size)
            count = self.sizer.vector_store_count()
        return {
            "ingested_rows": len(rows),
            "skipped_rows": skipped,
            "reset_store": reset_store,
            "collection": self.sizer.collection_name,
            "vector_store_count": count,
        }

    def reset_vector_store(self) -> Dict[str, Any]:
        with self._lock:
            self.sizer.reset_vector_store()
            count = self.sizer.vector_store_count()
        return {
            "reset": True,
            "collection": self.sizer.collection_name,
            "vector_store_count": count,
        }

    def get_rubric_text(self) -> Dict[str, Any]:
        path = self._rubric_path()
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        return {"path": path.as_posix(), "yaml_text": text}

    def set_rubric_text(self, yaml_text: str, validate_only: bool = False) -> Dict[str, Any]:
        parsed = yaml.safe_load(yaml_text)
        if not isinstance(parsed, dict):
            raise ValueError("Rubric YAML must deserialize to an object.")
        rubric = parsed.get("rubric")
        if not isinstance(rubric, dict):
            raise ValueError("Rubric YAML must include a top-level `rubric` object.")
        title = str(rubric.get("title", "")).strip()
        sizes = rubric.get("sizes") or []
        if not isinstance(sizes, list) or not sizes:
            raise ValueError("Rubric YAML must include `rubric.sizes` with at least one entry.")
        if validate_only:
            return {"valid": True, "title": title, "size_count": len(sizes)}

        path = self._rubric_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml_text, encoding="utf-8")
        with self._lock:
            # Refresh rubric immediately without full process restart.
            self.sizer.classifier.set_rubric_yaml(path.as_posix())
        return {"saved": True, "path": path.as_posix(), "title": title, "size_count": len(sizes)}

def create_app(
    config_path: str = default_config_path(),
    secrets_path: str | None = default_secrets_path(),
    base_dir: str | None = None,
    chroma_dir: str | None = None,
    collection: str | None = None,
    llm_endpoint: str | None = None,
    llm_model: str | None = None,
    embeddings_endpoint: str | None = None,
    embeddings_model: str | None = None,
    cache_dir: str | None = None,
    cache_enabled: bool | None = None,
) -> FastAPI:
    app = FastAPI(title="Request T-Shirt Sizer API", version="0.1")

    state = AppState(
        config_path=config_path,
        secrets_path=secrets_path if secrets_path and Path(secrets_path).exists() else None,
        base_dir=base_dir,
        chroma_dir=chroma_dir,
        collection=collection,
        llm_endpoint=llm_endpoint,
        llm_model=llm_model,
        embeddings_endpoint=embeddings_endpoint,
        embeddings_model=embeddings_model,
        cache_dir=cache_dir,
        cache_enabled=cache_enabled,
    )

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "config_path": state.config_path,
            "config_version": state.cfg.tshirt_sizer.version,
            "collection": state.cfg.tshirt_sizer.storage.collection,
            "chroma_dir": state.cfg.tshirt_sizer.storage.chroma_dir,
            "llm_endpoint": state.cfg.tshirt_sizer.llm.endpoint,
            "llm_model": state.cfg.tshirt_sizer.llm.model,
            "embeddings_endpoint": state.cfg.tshirt_sizer.embeddings.endpoint,
            "embeddings_model": state.cfg.tshirt_sizer.embeddings.model,
        }

    @app.get("/config")
    def config_dump():
        return state.config_dump()

    @app.get("/vector_store")
    def vector_store():
        return state.vector_store_status()

    @app.post("/predict")
    def predict(req: PredictRequest):
        try:
            return state.sizer.predict(req.raw_text)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/ingest")
    def ingest(req: IngestRequest):
        try:
            with state._lock:
                state.sizer.ingest_record(req.record_id, req.raw_text, req.label_size)
            return {"status": "ok", "record_id": req.record_id}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/ingest_csv")
    async def ingest_csv(
        file: UploadFile = File(...),
        reset_store: bool = Form(False),
    ):
        try:
            raw = await file.read()
            text = raw.decode("utf-8-sig")
            result = state.ingest_csv(text, reset_store=reset_store)
            result["filename"] = file.filename
            return result
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/vector_store/reset")
    def reset_vector_store():
        try:
            return state.reset_vector_store()
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/rubric")
    def get_rubric():
        try:
            return state.get_rubric_text()
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.put("/rubric")
    def update_rubric(req: RubricUpdateRequest):
        try:
            return state.set_rubric_text(req.yaml_text, req.validate_only)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return app
