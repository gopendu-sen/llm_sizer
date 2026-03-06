from __future__ import annotations
import argparse
import uvicorn
from .app import create_app
from ..config.load import default_config_path, default_secrets_path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=default_config_path())
    ap.add_argument("--secrets", default=default_secrets_path())
    ap.add_argument("--base_dir", default=None)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8088)
    ap.add_argument("--chroma_dir", default=None)
    ap.add_argument("--collection", default=None)
    ap.add_argument("--llm_endpoint", default=None)
    ap.add_argument("--llm_model", default=None)
    ap.add_argument("--embeddings_endpoint", default=None)
    ap.add_argument("--embeddings_model", default=None)
    ap.add_argument("--cache_dir", default=None)
    ap.add_argument("--cache_enabled", choices=["true","false"], default=None)
    args = ap.parse_args()

    app = create_app(
        config_path=args.config,
        secrets_path=args.secrets,
        base_dir=args.base_dir,
        chroma_dir=args.chroma_dir,
        collection=args.collection,
        llm_endpoint=args.llm_endpoint,
        llm_model=args.llm_model,
        embeddings_endpoint=args.embeddings_endpoint,
        embeddings_model=args.embeddings_model,
        cache_dir=args.cache_dir,
        cache_enabled=None if args.cache_enabled is None else args.cache_enabled == "true",
    )
    uvicorn.run(app, host=args.host, port=args.port)

if __name__ == "__main__":
    main()
