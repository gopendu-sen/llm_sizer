from __future__ import annotations
import argparse, json
from pathlib import Path
from ..config.load import apply_overrides, default_config_path, default_secrets_path, load_config
from ..pipeline import RequestSizer
from ..utils.paths import infer_base_dir

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=default_config_path())
    ap.add_argument("--secrets", default=default_secrets_path())
    ap.add_argument("--base_dir", default=None)
    ap.add_argument("--chroma_dir", default=None)
    ap.add_argument("--collection", default=None)
    ap.add_argument("--llm_endpoint", default=None)
    ap.add_argument("--llm_model", default=None)
    ap.add_argument("--embeddings_endpoint", default=None)
    ap.add_argument("--embeddings_model", default=None)
    ap.add_argument("--cache_dir", default=None)
    ap.add_argument("--cache_enabled", choices=["true","false"], default=None)
    ap.add_argument("--input_file", required=True)
    ap.add_argument("--output_file", default=None)
    args = ap.parse_args()

    cfg = load_config(args.config, args.secrets)
    cfg = apply_overrides(
        cfg,
        chroma_dir=args.chroma_dir,
        collection=args.collection,
        llm_endpoint=args.llm_endpoint,
        llm_model=args.llm_model,
        embeddings_endpoint=args.embeddings_endpoint,
        embeddings_model=args.embeddings_model,
        cache_dir=args.cache_dir,
        cache_enabled=None if args.cache_enabled is None else args.cache_enabled == "true",
    )

    sizer = RequestSizer(cfg, base_dir=infer_base_dir(args.config, args.base_dir))
    raw = Path(args.input_file).read_text(encoding="utf-8")
    out = sizer.predict(raw)
    txt = json.dumps(out, ensure_ascii=False, indent=2)
    if args.output_file:
        Path(args.output_file).write_text(txt, encoding="utf-8")
    print(txt)
