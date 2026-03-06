from __future__ import annotations
import argparse, json
from pathlib import Path
from ..eval.evaluator import evaluate_cv
from ..config.load import default_config_path, default_secrets_path
from ..utils.paths import infer_base_dir

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=default_config_path())
    ap.add_argument("--secrets", default=default_secrets_path())
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--base_dir", default=None)
    ap.add_argument("--chroma_dir", default=None)
    ap.add_argument("--collection", default=None)
    ap.add_argument("--llm_endpoint", default=None)
    ap.add_argument("--llm_model", default=None)
    ap.add_argument("--embeddings_endpoint", default=None)
    ap.add_argument("--embeddings_model", default=None)
    ap.add_argument("--cache_dir", default=None)
    ap.add_argument("--cache_enabled", choices=["true","false"], default=None)
    ap.add_argument("--output_file", default=None)
    args = ap.parse_args()

    out = evaluate_cv(
        args.config,
        args.dataset,
        args.folds,
        infer_base_dir(args.config, args.base_dir),
        args.secrets,
        args.chroma_dir,
        args.collection,
        args.llm_endpoint,
        args.llm_model,
        args.embeddings_endpoint,
        args.embeddings_model,
        args.cache_dir,
        None if args.cache_enabled is None else args.cache_enabled == "true",
    )
    txt = json.dumps(out, ensure_ascii=False, indent=2)
    if args.output_file:
        Path(args.output_file).write_text(txt, encoding="utf-8")
    print(txt)
