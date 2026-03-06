from __future__ import annotations
from typing import Any, Dict, List
from collections import defaultdict, Counter
from difflib import SequenceMatcher
from ..store.chroma_store import ChromaVectorStore
from ..llm.openai_compat import OpenAICompatEmbeddingsClient

def _f(x, d=0.0):
    try: return float(x)
    except: return d

class Candidate:
    def __init__(self, record_id: str, label_size: str, view: str, doc: str, score: float):
        self.record_id = record_id
        self.label_size = label_size
        self.view = view
        self.doc = doc
        self.score = score

class Retriever:
    def __init__(self, embeddings: OpenAICompatEmbeddingsClient, store: ChromaVectorStore):
        self.embeddings = embeddings
        self.store = store

    def _semantic_dedupe(self, candidates: List[Candidate], threshold: float) -> List[Candidate]:
        kept: List[Candidate] = []
        for cand in candidates:
            cand_text = " ".join((cand.doc or "").lower().split())
            is_duplicate = False
            for prev in kept:
                prev_text = " ".join((prev.doc or "").lower().split())
                if not cand_text or not prev_text:
                    continue
                if SequenceMatcher(None, cand_text, prev_text).ratio() >= threshold:
                    is_duplicate = True
                    break
            if not is_duplicate:
                kept.append(cand)
        return kept

    def retrieve_candidate_pool(
        self,
        query_texts: Dict[str,str],
        query_views_cfg: List[Dict[str, Any]],
        pool_cfg: Dict[str, Any],
        dedupe_cfg: Dict[str, Any] | None = None,
    ) -> List[Candidate]:
        best_per_record: Dict[str, Candidate] = {}
        scores_per_record: Dict[str, List[float]] = defaultdict(list)
        all_candidates: List[Candidate] = []

        for qv in query_views_cfg:
            name = qv["name"]
            weight = _f(qv.get("weight", 1.0), 1.0)
            top_k = int(qv.get("top_k", 20))
            qt = query_texts.get(name) or query_texts.get("full") or ""
            emb = self.embeddings.embed([qt])[0]
            res = self.store.query(emb, n_results=top_k, where={"view": name})
            docs = res["documents"][0]
            metas = res["metadatas"][0]
            dists = res.get("distances", [[1.0]*len(docs)])[0]

            for doc, meta, dist in zip(docs, metas, dists):
                sim = 1.0 - _f(dist, 1.0)
                if sim < _f(pool_cfg.get("min_similarity", 0.0), 0.0):
                    continue
                score = weight * sim
                rid = meta.get("record_id")
                if not rid:
                    continue
                cand = Candidate(rid, meta.get("label_size"), meta.get("view"), doc, score)
                all_candidates.append(cand)
                scores_per_record[rid].append(score)
                if rid not in best_per_record or cand.score > best_per_record[rid].score:
                    best_per_record[rid] = cand

        dedupe_cfg = dedupe_cfg or {}
        dedupe_enabled = bool(dedupe_cfg.get("enabled", True))
        if not dedupe_enabled:
            ranked = sorted(all_candidates, key=lambda c: c.score, reverse=True)
            max_unique = int(pool_cfg.get("max_unique_records", len(ranked)))
            if max_unique > 0:
                ranked = ranked[:max_unique]
            topN = int(pool_cfg.get("final_top_n", 40))
            return ranked[:topN]

        agg_mode = (pool_cfg.get("score_aggregation") or "weighted_sum").lower()
        aggregated: List[Candidate] = []
        for rid, base in best_per_record.items():
            raw_scores = scores_per_record.get(rid, [base.score])
            if agg_mode == "max":
                final_score = max(raw_scores)
            elif agg_mode == "avg":
                final_score = sum(raw_scores) / max(1, len(raw_scores))
            else:
                final_score = sum(raw_scores)
            aggregated.append(Candidate(base.record_id, base.label_size, base.view, base.doc, final_score))

        ranked = sorted(aggregated, key=lambda c: c.score, reverse=True)
        max_unique = int(pool_cfg.get("max_unique_records", len(ranked)))
        if max_unique > 0:
            ranked = ranked[:max_unique]

        if dedupe_cfg.get("enabled") and dedupe_cfg.get("strategy") == "semantic":
            threshold = _f(dedupe_cfg.get("semantic_threshold", 0.94), 0.94)
            ranked = self._semantic_dedupe(ranked, threshold)

        topN = int(pool_cfg.get("final_top_n", 40))
        return ranked[:topN]

class Curator:
    def __init__(self, ordered_sizes: List[str]):
        self.ordered = ordered_sizes

    def pick_center_label(self, top: List[Candidate], top_n: int = 12) -> str:
        labs = [c.label_size for c in top[:top_n] if c.label_size]
        return Counter(labs).most_common(1)[0][0] if labs else "S"

    def pack_top_n(self, top: List[Candidate], n: int) -> List[Candidate]:
        return top[:n]

    def pack_balanced(self, top: List[Candidate], target_total: int, per_label_cap: int) -> List[Candidate]:
        by = defaultdict(list)
        for c in top:
            by[c.label_size].append(c)
        labels = [s for s in self.ordered if s in by]
        out, used = [], Counter()
        while len(out) < target_total:
            progressed = False
            for lab in labels:
                if len(out) >= target_total:
                    break
                if used[lab] >= per_label_cap:
                    continue
                if by[lab]:
                    out.append(by[lab].pop(0))
                    used[lab] += 1
                    progressed = True
            if not progressed:
                break
        return out

    def pack_boundary(self, top: List[Candidate], center: str, quotas: Dict[str,int]) -> List[Candidate]:
        lower, upper = None, None
        if center in self.ordered:
            i = self.ordered.index(center)
            if i-1 >= 0: lower = self.ordered[i-1]
            if i+1 < len(self.ordered): upper = self.ordered[i+1]

        by = defaultdict(list)
        for c in top:
            by[c.label_size].append(c)

        out = []
        def take(lab, n):
            if not lab: return
            for _ in range(n):
                if by[lab]:
                    out.append(by[lab].pop(0))

        take(center, quotas.get("center", 4))
        take(lower, quotas.get("lower_adjacent", 4))
        take(upper, quotas.get("upper_adjacent", 2))
        return out

    def pack_risk(self, top: List[Candidate], always_labels: List[str], always_count: int, keywords: List[str], keyword_hit_count: int, target_total: int) -> List[Candidate]:
        out, used = [], set()
        for lab in always_labels or []:
            for c in top:
                if len([x for x in out if x.label_size == lab]) >= always_count:
                    break
                if c.label_size == lab and c.record_id not in used:
                    out.append(c); used.add(c.record_id)
        kws = [k.lower() for k in (keywords or [])]
        for c in top:
            if len(out) >= always_count + keyword_hit_count:
                break
            if c.record_id in used:
                continue
            d = (c.doc or "").lower()
            if any(k in d for k in kws):
                out.append(c); used.add(c.record_id)
        for c in top:
            if len(out) >= target_total:
                break
            if c.record_id in used:
                continue
            out.append(c); used.add(c.record_id)
        return out[:target_total]

    def inject_contrasts(
        self,
        pack: List[Candidate],
        top: List[Candidate],
        max_same_ratio: float,
        inject_count: int,
        adjacent_only: bool = True,
    ) -> List[Candidate]:
        if not pack:
            return pack
        labs = [c.label_size for c in pack]
        top_lab, top_cnt = Counter(labs).most_common(1)[0]
        if top_cnt / max(1, len(pack)) <= max_same_ratio:
            return pack

        target_labels = []
        if adjacent_only:
            if top_lab in self.ordered:
                i = self.ordered.index(top_lab)
                if i-1 >= 0: target_labels.append(self.ordered[i-1])
                if i+1 < len(self.ordered): target_labels.append(self.ordered[i+1])
        else:
            target_labels = [lab for lab in self.ordered if lab != top_lab]

        inject = []
        existing = {c.record_id for c in pack}
        for adj in target_labels:
            for c in top:
                if c.label_size == adj and c.record_id not in existing:
                    inject.append(c)
                    if len(inject) >= inject_count:
                        break
            if len(inject) >= inject_count:
                break
        if not inject:
            return pack
        return pack[:max(0, len(pack)-len(inject))] + inject
