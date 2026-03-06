from __future__ import annotations

import sys
import unittest

from tests._stubs import fresh_import, install_chromadb_stub, install_requests_stub


class FakeEmbeddings:
    def embed(self, texts):
        return [[0.1] for _ in texts]


class FakeStore:
    def __init__(self, by_view):
        self.by_view = by_view

    def query(self, embedding, n_results=10, where=None):
        view = (where or {}).get("view")
        rows = self.by_view.get(view, [])
        docs = [r["doc"] for r in rows][:n_results]
        metas = [r["meta"] for r in rows][:n_results]
        dists = [r["dist"] for r in rows][:n_results]
        return {"documents": [docs], "metadatas": [metas], "distances": [dists]}


class RetrieverTests(unittest.TestCase):
    def _load_module(self):
        install_requests_stub([])
        install_chromadb_stub()
        for mod_name in [
            "sizer_core.llm.openai_compat",
            "sizer_core.store.chroma_store",
            "sizer_core.retrieve.retriever",
        ]:
            if mod_name in sys.modules:
                del sys.modules[mod_name]
        return fresh_import("sizer_core.retrieve.retriever")

    def test_weighted_sum_aggregation(self):
        mod = self._load_module()
        store = FakeStore(
            {
                "full": [
                    {"doc": "A full", "meta": {"record_id": "A", "label_size": "S", "view": "full"}, "dist": 0.1},
                    {"doc": "B full", "meta": {"record_id": "B", "label_size": "M", "view": "full"}, "dist": 0.2},
                ],
                "meta": [
                    {"doc": "A meta", "meta": {"record_id": "A", "label_size": "S", "view": "meta"}, "dist": 0.5},
                ],
            }
        )
        retriever = mod.Retriever(FakeEmbeddings(), store)
        out = retriever.retrieve_candidate_pool(
            query_texts={"full": "x", "meta": "y"},
            query_views_cfg=[
                {"name": "full", "weight": 0.5, "top_k": 5},
                {"name": "meta", "weight": 0.5, "top_k": 5},
            ],
            pool_cfg={"score_aggregation": "weighted_sum", "max_unique_records": 10, "final_top_n": 10, "min_similarity": 0.0},
            dedupe_cfg={"enabled": True, "strategy": "record_id"},
        )
        self.assertEqual([c.record_id for c in out], ["A", "B"])
        self.assertAlmostEqual(out[0].score, 0.7, places=6)

    def test_avg_aggregation_changes_ranking(self):
        mod = self._load_module()
        store = FakeStore(
            {
                "full": [
                    {"doc": "A full", "meta": {"record_id": "A", "label_size": "S", "view": "full"}, "dist": 0.1},
                    {"doc": "B full", "meta": {"record_id": "B", "label_size": "M", "view": "full"}, "dist": 0.2},
                ],
                "meta": [
                    {"doc": "A meta", "meta": {"record_id": "A", "label_size": "S", "view": "meta"}, "dist": 0.5},
                ],
            }
        )
        retriever = mod.Retriever(FakeEmbeddings(), store)
        out = retriever.retrieve_candidate_pool(
            query_texts={"full": "x", "meta": "y"},
            query_views_cfg=[
                {"name": "full", "weight": 0.5, "top_k": 5},
                {"name": "meta", "weight": 0.5, "top_k": 5},
            ],
            pool_cfg={"score_aggregation": "avg", "max_unique_records": 10, "final_top_n": 10, "min_similarity": 0.0},
            dedupe_cfg={"enabled": True, "strategy": "record_id"},
        )
        self.assertEqual([c.record_id for c in out], ["B", "A"])

    def test_dedupe_disabled_keeps_duplicates(self):
        mod = self._load_module()
        store = FakeStore(
            {
                "full": [
                    {"doc": "A full", "meta": {"record_id": "A", "label_size": "S", "view": "full"}, "dist": 0.1},
                ],
                "meta": [
                    {"doc": "A meta", "meta": {"record_id": "A", "label_size": "S", "view": "meta"}, "dist": 0.2},
                ],
            }
        )
        retriever = mod.Retriever(FakeEmbeddings(), store)
        out = retriever.retrieve_candidate_pool(
            query_texts={"full": "x", "meta": "y"},
            query_views_cfg=[
                {"name": "full", "weight": 1.0, "top_k": 5},
                {"name": "meta", "weight": 1.0, "top_k": 5},
            ],
            pool_cfg={"score_aggregation": "weighted_sum", "max_unique_records": 10, "final_top_n": 10, "min_similarity": 0.0},
            dedupe_cfg={"enabled": False},
        )
        self.assertEqual([c.record_id for c in out], ["A", "A"])

    def test_semantic_dedupe_prunes_similar_docs(self):
        mod = self._load_module()
        store = FakeStore(
            {
                "full": [
                    {"doc": "same payload", "meta": {"record_id": "A", "label_size": "S", "view": "full"}, "dist": 0.1},
                    {"doc": "same payload", "meta": {"record_id": "B", "label_size": "S", "view": "full"}, "dist": 0.12},
                ],
            }
        )
        retriever = mod.Retriever(FakeEmbeddings(), store)
        out = retriever.retrieve_candidate_pool(
            query_texts={"full": "x"},
            query_views_cfg=[{"name": "full", "weight": 1.0, "top_k": 5}],
            pool_cfg={"score_aggregation": "max", "max_unique_records": 10, "final_top_n": 10, "min_similarity": 0.0},
            dedupe_cfg={"enabled": True, "strategy": "semantic", "semantic_threshold": 0.9},
        )
        self.assertEqual(len(out), 1)


if __name__ == "__main__":
    unittest.main()
