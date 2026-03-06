from __future__ import annotations
from typing import Any, Dict
from collections import Counter
import uuid
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from ..pipeline import RequestSizer
from ..config.load import apply_overrides, load_config

def topk_hit(probs: Dict[str,float], true_label: str, k: int = 1) -> bool:
    ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)
    return true_label in [x[0] for x in ranked[:k]]

def evaluate_cv(
    app_yml: str,
    dataset_csv: str,
    folds: int = 5,
    base_dir: str = ".",
    secrets_yml: str | None = None,
    chroma_dir: str | None = None,
    collection: str | None = None,
    llm_endpoint: str | None = None,
    llm_model: str | None = None,
    embeddings_endpoint: str | None = None,
    embeddings_model: str | None = None,
    cache_dir: str | None = None,
    cache_enabled: bool | None = None,
) -> Dict[str, Any]:
    cfg = load_config(app_yml, secrets_yml)
    cfg = apply_overrides(
        cfg,
        chroma_dir=chroma_dir,
        collection=collection,
        llm_endpoint=llm_endpoint,
        llm_model=llm_model,
        embeddings_endpoint=embeddings_endpoint,
        embeddings_model=embeddings_model,
        cache_dir=cache_dir,
        cache_enabled=cache_enabled,
    )

    df = pd.read_csv(dataset_csv).dropna(subset=["record_id","raw_text","label_size"]).reset_index(drop=True)
    X = df["raw_text"].tolist()
    y = df["label_size"].tolist()

    if folds < 2:
        raise ValueError("`folds` must be >= 2 for cross-validation.")
    label_counts = Counter(y)
    min_count = min(label_counts.values()) if label_counts else 0
    if folds > min_count:
        raise ValueError(
            f"`folds`={folds} is too high for the dataset. Minimum samples in any label is {min_count}."
        )

    skf = StratifiedKFold(n_splits=folds, shuffle=True, random_state=42)
    rows = []
    fold = 0
    run_id = uuid.uuid4().hex[:8]
    base_collection = cfg.tshirt_sizer.storage.collection
    for tr, te in skf.split(X, y):
        fold += 1
        # Isolate each fold in a unique collection to prevent train/test leakage.
        cfg.tshirt_sizer.storage.collection = f"{base_collection}__cv_{run_id}_f{fold}"
        sizer = RequestSizer(cfg, base_dir=base_dir)
        for i in tr:
            sizer.ingest_record(str(df.loc[i,"record_id"]), str(df.loc[i,"raw_text"]), str(df.loc[i,"label_size"]))
        for i in te:
            pred = sizer.predict(str(df.loc[i,"raw_text"]))
            probs = pred["ensemble"]["probabilities"]
            rows.append({
                "fold": fold,
                "record_id": str(df.loc[i,"record_id"]),
                "true": str(df.loc[i,"label_size"]),
                "pred": pred["ensemble"]["top1"]["size"],
                "top1_hit": topk_hit(probs, str(df.loc[i,"label_size"]), 1),
                "top2_hit": topk_hit(probs, str(df.loc[i,"label_size"]), 2),
                "decision_action": pred["decision"]["action"],
                "top1_prob": float(pred["ensemble"]["top1"]["prob"]),
            })

    res = pd.DataFrame(rows)
    return {
        "summary": {
            "folds": folds,
            "n": int(len(res)),
            "top1_accuracy": float(res["top1_hit"].mean()) if len(res) else 0.0,
            "top2_accuracy": float(res["top2_hit"].mean()) if len(res) else 0.0,
            "auto_assign_rate": float((res["decision_action"]=="auto_assign").mean()) if len(res) else 0.0,
        },
        "details": rows
    }
