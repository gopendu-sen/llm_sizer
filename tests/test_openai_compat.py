from __future__ import annotations

import sys
import unittest

from tests._stubs import fresh_import, install_requests_stub


class OpenAICompatClientTests(unittest.TestCase):
    def setUp(self):
        install_requests_stub([])
        fresh_import("sizer_core.llm.openai_compat")

    def _reload_with_responses(self, responses):
        install_requests_stub(responses)
        if "sizer_core.llm.openai_compat" in sys.modules:
            del sys.modules["sizer_core.llm.openai_compat"]
        return fresh_import("sizer_core.llm.openai_compat")

    def test_normalize_endpoint(self):
        mod = self._reload_with_responses([])
        self.assertEqual(
            mod._normalize_endpoint("http://localhost:8000", "chat"),
            "http://localhost:8000/v1/chat/completions",
        )
        self.assertEqual(
            mod._normalize_endpoint("localhost:8000/v1", "embeddings"),
            "http://localhost:8000/v1/embeddings",
        )
        self.assertEqual(
            mod._normalize_endpoint("http://localhost:8000/v1/chat/completions", "chat"),
            "http://localhost:8000/v1/chat/completions",
        )

    def test_chat_json_parses_string_content(self):
        mod = self._reload_with_responses([
            {"choices": [{"message": {"content": "{\"x\": 1}"}}]}
        ])
        client = mod.OpenAICompatChatClient("http://localhost:8000", "qwen")
        out = client.chat_json("sys", "user")
        self.assertEqual(out["x"], 1)

    def test_chat_json_parses_list_content(self):
        mod = self._reload_with_responses([
            {"choices": [{"message": {"content": [{"type": "text", "text": "{\"k\": 9}"}]}}]}
        ])
        client = mod.OpenAICompatChatClient("http://localhost:8000/v1", "qwen")
        out = client.chat_json("sys", "user")
        self.assertEqual(out["k"], 9)

    def test_chat_json_accepts_direct_json(self):
        mod = self._reload_with_responses([{"result": "ok"}])
        client = mod.OpenAICompatChatClient("http://localhost:8000", "qwen")
        out = client.chat_json("sys", "user")
        self.assertEqual(out, {"result": "ok"})

    def test_embeddings_orders_by_index(self):
        mod = self._reload_with_responses([
            {
                "data": [
                    {"index": 1, "embedding": [2.0]},
                    {"index": 0, "embedding": [1.0]},
                ]
            }
        ])
        client = mod.OpenAICompatEmbeddingsClient("http://localhost:8000", "embed")
        out = client.embed(["a", "b"])
        self.assertEqual(out, [[1.0], [2.0]])


if __name__ == "__main__":
    unittest.main()
