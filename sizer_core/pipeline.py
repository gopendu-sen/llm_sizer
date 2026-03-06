from __future__ import annotations
from typing import Any, Dict, List
from pathlib import Path
from collections import Counter
from .config.models import RootConfig
from .llm.openai_compat import OpenAICompatChatClient, OpenAICompatEmbeddingsClient
from .utils.cache import DiskCache
from .extract.extractor import IntakeExtractor
from .extract.enricher import IntakeEnricher
from .store.chroma_store import ChromaVectorStore
from .embed.indexer import MultiViewIndexer
from .retrieve.retriever import Retriever, Curator
from .classify.classifier import LLMClassifier, ensemble_results

class RequestSizer:
    def __init__(self, cfg: RootConfig, base_dir: str):
        self.cfg = cfg.tshirt_sizer
        self.base_dir = Path(base_dir).resolve()

        cache_dir = self._resolve_path(self.cfg.cache.dir)
        chroma_dir = self._resolve_path(self.cfg.storage.chroma_dir)

        self.cfg.cache.dir = cache_dir.as_posix()
        self.cfg.storage.chroma_dir = chroma_dir.as_posix()

        cache = DiskCache(self.cfg.cache.dir, enabled=self.cfg.cache.enabled)

        self.llm = OpenAICompatChatClient(self.cfg.llm.endpoint, self.cfg.llm.model, self.cfg.llm.api_key_env, self.cfg.llm.timeout_s)
        self.embed = OpenAICompatEmbeddingsClient(self.cfg.embeddings.endpoint, self.cfg.embeddings.model, self.cfg.embeddings.api_key_env, self.cfg.embeddings.timeout_s)

        self.store = ChromaVectorStore(
            self.cfg.storage.chroma_dir,
            self.cfg.storage.collection,
            self.cfg.storage.distance,
        )

        self.extractor = IntakeExtractor(
            self.llm,
            system_prompt_path=self._resolve_path(self.cfg.prompts.extractor_system_path).as_posix(),
            user_template_path=self._resolve_path(self.cfg.prompts.extractor_user_template_path).as_posix(),
            temperature=self.cfg.llm.temperature,
            max_tokens=self.cfg.llm.max_tokens,
            cache=cache,
        )
        self.enricher = IntakeEnricher(
            self.llm,
            system_prompt_path=self._resolve_path(self.cfg.prompts.enricher_system_path).as_posix(),
            user_template_path=self._resolve_path(self.cfg.prompts.enricher_user_template_path).as_posix(),
            temperature=self.cfg.llm.temperature,
            max_tokens=self.cfg.llm.max_tokens,
            cache=cache,
        )
        self.indexer = MultiViewIndexer(self.embed, self.store, base_dir=self.base_dir.as_posix())

        self.retriever = Retriever(self.embed, self.store)
        self.curator = Curator(self.cfg.sizes.ordered)
        self.classifier = LLMClassifier(
            self.llm,
            system_prompt_path=self._resolve_path(self.cfg.prompts.system_classifier_path).as_posix(),
            user_template_path=self._resolve_path(self.cfg.prompts.user_classifier_template_path).as_posix(),
            rubric_snippet_path=self._resolve_path(self.cfg.prompts.rubric_snippet_path).as_posix(),
            cache=cache,
        )
        self.classifier.set_rubric_yaml(self._resolve_path(self.cfg.prompts.rubric_yaml_path).as_posix())

    @property
    def collection_name(self) -> str:
        return self.cfg.storage.collection

    def reset_vector_store(self) -> None:
        self.store.reset()

    def vector_store_count(self) -> int:
        return self.store.count()

    def _resolve_path(self, path: str) -> Path:
        p = Path(path).expanduser()
        if p.is_absolute():
            return p.resolve()
        return (self.base_dir / p).resolve()

    def ingest_record(self, record_id: str, raw_text: str, label_size: str):
        req_json = self.extractor.extract(raw_text)
        rubric_features = self.enricher.enrich(req_json)
        views = [v.model_dump() for v in self.cfg.indexing.views]
        self.indexer.upsert_record(record_id, req_json, label_size, rubric_features, views)

    def _query_texts(self, req_json: Dict[str, Any]) -> Dict[str, str]:
        full = f"{req_json.get('request_name','')}\n{req_json.get('request_type','')}\n{req_json.get('request_description','')}\n{req_json.get('expected_scope_auth','')}\nPlatforms: {req_json.get('platforms_impacted',[])}\nChannel: {req_json.get('channel')}"
        scope = f"{req_json.get('request_description','')}\n{req_json.get('expected_scope_auth','')}\nPlatforms: {req_json.get('platforms_impacted',[])}"
        meta = f"Type: {req_json.get('request_type')} | Channel: {req_json.get('channel')} | Country: {req_json.get('country')} | Funding: {req_json.get('funding')} | Roadmap Plan: {req_json.get('roadmap_plan')} | Customers: {req_json.get('estimated_customers_impacted')}"
        return {"full": full, "scope": scope, "meta": meta}

    def _backfill_pack(self, pack: List[Any], candidates: List[Any], target_size: int) -> List[Any]:
        if len(pack) >= target_size:
            return pack
        used = {c.record_id for c in pack}
        out = list(pack)
        for c in candidates:
            if c.record_id in used:
                continue
            out.append(c)
            used.add(c.record_id)
            if len(out) >= target_size:
                break
        return out

    def _render_examples(self, candidates: List[Any], max_chars: int) -> List[Dict[str, Any]]:
        out = []
        include_record_id = self.cfg.curation.example_rendering.include_record_id
        for c in candidates:
            desc = (c.doc or "").strip().replace("\n"," ")
            item = {
                "label_size": c.label_size,
                "short_description": desc[:max_chars],
                "signals": []
            }
            if include_record_id:
                item["record_id"] = c.record_id
            out.append(item)
        return out

    def _hard_out_of_scope(self, raw_text: str) -> bool:
        t = raw_text.lower()
        return any(k.lower() in t for k in self.cfg.gating.out_of_scope.hard_keywords)

    def predict(self, raw_text: str) -> Dict[str, Any]:
        req_json = self.extractor.extract(raw_text)
        rubric_features = self.enricher.enrich(req_json)

        top40 = self.retriever.retrieve_candidate_pool(
            query_texts=self._query_texts(req_json),
            query_views_cfg=[qv.model_dump() for qv in self.cfg.retrieval.query_views],
            pool_cfg=self.cfg.retrieval.candidate_pool.model_dump(),
            dedupe_cfg=self.cfg.retrieval.dedupe.model_dump(),
        )

        pack_examples: Dict[str, List[Dict[str, Any]]] = {}
        pack_diagnostics: Dict[str, Dict[str, Any]] = {}
        for p in self.cfg.classifiers.packs:
            sel = p.selection
            target = self.cfg.curation.example_pack.target_examples

            if sel.mode == "top_n":
                pack = self.curator.pack_top_n(top40, sel.n_from_top or target)
            elif sel.mode == "balanced":
                pack = self.curator.pack_balanced(top40, sel.target_total or target, sel.per_label_cap or 2)
            elif sel.mode == "boundary":
                center = self.curator.pick_center_label(top40, 12 if sel.center_label_heuristic=="top12_mode" else 20)
                pack = self.curator.pack_boundary(top40, center, sel.quotas or {"center":4,"lower_adjacent":4,"upper_adjacent":2})
            elif sel.mode == "risk":
                pack = self.curator.pack_risk(
                    top40,
                    sel.always_include_labels or ["L"],
                    sel.always_include_count or 2,
                    sel.big_change_keywords or [],
                    sel.keyword_hit_count or 3,
                    target
                )
            elif sel.mode == "rubric":
                pack = self.curator.pack_balanced(top40, sel.target_total or target, sel.per_label_cap or 2)
            else:
                pack = self.curator.pack_balanced(top40, target, 2)

            backfill_target = max(self.cfg.curation.example_pack.min_examples, 1)
            should_backfill = sel.backfill_from_candidate_pool if sel.backfill_from_candidate_pool is not None else True
            backfill_applied = False
            if should_backfill and len(pack) < backfill_target:
                backfill_applied = True
                pack = self._backfill_pack(pack, top40, backfill_target)

            allow_contrast = sel.allow_contrast_injection if sel.allow_contrast_injection is not None else True
            if (
                allow_contrast
                and self.cfg.curation.diversification.enforce_label_diversity
                and self.cfg.curation.diversification.contrast_injection.enabled
            ):
                pack = self.curator.inject_contrasts(
                    pack, top40,
                    self.cfg.curation.diversification.max_same_label_ratio,
                    self.cfg.curation.diversification.contrast_injection.count,
                    self.cfg.curation.diversification.contrast_injection.adjacent_only,
                )

            label_counts = dict(Counter([c.label_size for c in pack if c.label_size]))
            pack_diagnostics[p.id] = {
                "selection_mode": sel.mode,
                "examples_count": len(pack),
                "label_distribution": label_counts,
                "backfill_used": backfill_applied,
                "contrast_injection_enabled": bool(allow_contrast),
            }
            pack_examples[p.id] = self._render_examples(pack[:self.cfg.curation.example_pack.max_examples], self.cfg.curation.example_rendering.max_chars_description)

        results = []
        for p in self.cfg.classifiers.packs:
            pid = p.id
            out = self.classifier.classify(
                pid,
                {"request": req_json, "rubric_features": rubric_features},
                pack_examples[pid],
                self.cfg.llm.temperature,
                self.cfg.llm.max_tokens
            )
            out["_pack_id"] = pid
            results.append(out)

        ens = ensemble_results(results, weights=None if self.cfg.ensemble.method=="avg_probs" else self.cfg.ensemble.weights)

        hard_oos = self._hard_out_of_scope(raw_text)
        top1 = ens["top1"]; top2 = ens["top2"]
        margin = float(top1["prob"]) - float(top2["prob"])
        agree = int(ens["agreement"])
        ai_estimatable = set(self.cfg.sizes.ai_estimatable)
        manual_only = set(self.cfg.sizes.manual_only)

        if hard_oos or ens["any_out_of_scope"]:
            decision = {
                "action": self.cfg.gating.out_of_scope.action,
                "predicted_size": "MANUAL" if self.cfg.gating.out_of_scope.action == "manual" else top1["size"],
                "reason": "out_of_scope_trigger",
            }
        elif top1["size"] in manual_only:
            decision = {
                "action": "manual",
                "predicted_size": top1["size"],
                "reason": "manual_only_size",
            }
        elif top1["size"] not in ai_estimatable:
            decision = {
                "action": "manual",
                "predicted_size": top1["size"],
                "reason": "not_ai_estimatable",
            }
        else:
            if top1["prob"] >= self.cfg.gating.auto_assign.min_top1_prob and margin >= self.cfg.gating.auto_assign.min_margin_top1_top2 and agree >= self.cfg.gating.auto_assign.min_agreement:
                decision = {"action":"auto_assign","predicted_size":top1["size"]}
            else:
                decision = {"action":self.cfg.gating.if_not_confident.action,"predicted_size":top1["size"],"top2":top2["size"]}

        candidate_rows = [{"record_id": c.record_id, "label_size": c.label_size, "view": c.view, "score": c.score} for c in top40]
        top1_prob = float(top1["prob"])
        top2_prob = float(top2["prob"])
        gating_cfg = self.cfg.gating.auto_assign
        estimation_trace = {
            "steps": [
                "extract_request",
                "derive_rubric_features",
                "retrieve_candidates",
                "curate_example_packs",
                "run_llm_classifiers",
                "ensemble_probabilities",
                "apply_gating",
            ],
            "retrieval": {
                "candidate_count": len(candidate_rows),
                "top_candidate_record_id": candidate_rows[0]["record_id"] if candidate_rows else None,
                "query_views": [qv.model_dump() for qv in self.cfg.retrieval.query_views],
            },
            "pack_diagnostics": pack_diagnostics,
            "ensemble": {
                "top1_size": top1["size"],
                "top1_prob": top1_prob,
                "top2_size": top2["size"],
                "top2_prob": top2_prob,
                "margin_top1_top2": margin,
                "agreement": agree,
            },
            "gating_checks": {
                "hard_out_of_scope": hard_oos,
                "any_classifier_out_of_scope": bool(ens["any_out_of_scope"]),
                "is_manual_only_size": top1["size"] in manual_only,
                "is_ai_estimatable_size": top1["size"] in ai_estimatable,
                "thresholds": {
                    "min_top1_prob": gating_cfg.min_top1_prob,
                    "min_margin_top1_top2": gating_cfg.min_margin_top1_top2,
                    "min_agreement": gating_cfg.min_agreement,
                },
                "threshold_pass": {
                    "top1_prob": top1_prob >= gating_cfg.min_top1_prob,
                    "margin": margin >= gating_cfg.min_margin_top1_top2,
                    "agreement": agree >= gating_cfg.min_agreement,
                },
            },
            "final_decision": decision,
        }
        return {
            "request_json": req_json,
            "rubric_features": rubric_features,
            "candidate_top40": candidate_rows,
            "candidate_pool": candidate_rows,
            "packs": pack_examples,
            "classifier_outputs": results,
            "ensemble": ens,
            "decision": decision,
            "estimation_trace": estimation_trace,
        }
