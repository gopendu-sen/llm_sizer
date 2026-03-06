from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping

import yaml

from .models import RootConfig


def default_config_path() -> str:
    candidates = [
        os.getenv("TSHIRT_SIZER_CONFIG_PATH"),
        "config.yml",
        "configs/app.yml",
    ]
    for candidate in candidates:
        if not candidate:
            continue
        p = Path(candidate)
        if p.exists():
            return p.as_posix()
    return "configs/app.yml"


def default_secrets_path() -> str | None:
    candidates = [
        os.getenv("TSHIRT_SIZER_SECRETS_PATH"),
        "configs/secrets.yml",
    ]
    for candidate in candidates:
        if not candidate:
            continue
        p = Path(candidate)
        if p.exists():
            return p.as_posix()
    return None


def load_yaml(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def apply_overrides(
    cfg: RootConfig,
    *,
    chroma_dir: str | None = None,
    collection: str | None = None,
    llm_endpoint: str | None = None,
    llm_model: str | None = None,
    embeddings_endpoint: str | None = None,
    embeddings_model: str | None = None,
    cache_dir: str | None = None,
    cache_enabled: bool | None = None,
) -> RootConfig:
    app = cfg.tshirt_sizer
    if chroma_dir:
        app.storage.chroma_dir = chroma_dir
    if collection:
        app.storage.collection = collection
    if llm_endpoint:
        app.llm.endpoint = llm_endpoint
    if llm_model:
        app.llm.model = llm_model
    if embeddings_endpoint:
        app.embeddings.endpoint = embeddings_endpoint
    if embeddings_model:
        app.embeddings.model = embeddings_model
    if cache_dir:
        app.cache.dir = cache_dir
    if cache_enabled is not None:
        app.cache.enabled = cache_enabled
    return cfg


def apply_env_overrides(cfg: RootConfig, env: Mapping[str, str] | None = None) -> RootConfig:
    env = env or os.environ
    return apply_overrides(
        cfg,
        chroma_dir=env.get("TSHIRT_SIZER_CHROMA_DIR"),
        collection=env.get("TSHIRT_SIZER_COLLECTION"),
        llm_endpoint=env.get("TSHIRT_SIZER_LLM_ENDPOINT"),
        llm_model=env.get("TSHIRT_SIZER_LLM_MODEL"),
        embeddings_endpoint=env.get("TSHIRT_SIZER_EMBEDDINGS_ENDPOINT"),
        embeddings_model=env.get("TSHIRT_SIZER_EMBEDDINGS_MODEL"),
        cache_dir=env.get("TSHIRT_SIZER_CACHE_DIR"),
        cache_enabled=_parse_bool(env["TSHIRT_SIZER_CACHE_ENABLED"]) if "TSHIRT_SIZER_CACHE_ENABLED" in env else None,
    )


def load_config(app_yml: str, secrets_yml: str | None = None) -> RootConfig:
    app = load_yaml(app_yml)
    if secrets_yml and Path(secrets_yml).exists():
        sec = load_yaml(secrets_yml) or {}
        if sec.get("llm_api_key"):
            os.environ.setdefault("LLM_API_KEY", sec["llm_api_key"])
        if sec.get("embed_api_key"):
            os.environ.setdefault("EMBED_API_KEY", sec["embed_api_key"])
    cfg = RootConfig.model_validate(app)
    return apply_env_overrides(cfg)
