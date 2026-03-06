from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from tests._stubs import fresh_import, install_requests_stub


class FakeLLM:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def chat_json(self, system, user, temperature=0.2, max_tokens=900):
        self.calls.append(
            {
                "system": system,
                "user": user,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
        return self.payload


class ExtractEnrichParamTests(unittest.TestCase):
    def _load_modules(self):
        install_requests_stub([])
        for mod_name in [
            "sizer_core.llm.openai_compat",
            "sizer_core.extract.extractor",
            "sizer_core.extract.enricher",
        ]:
            if mod_name in sys.modules:
                del sys.modules[mod_name]
        extractor_mod = fresh_import("sizer_core.extract.extractor")
        enricher_mod = fresh_import("sizer_core.extract.enricher")
        return extractor_mod, enricher_mod

    def test_extractor_uses_configured_generation_params(self):
        extractor_mod, _ = self._load_modules()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            system = root / "system.md"
            user = root / "user.md"
            system.write_text("extract system", encoding="utf-8")
            user.write_text("{{RAW_TEXT}}", encoding="utf-8")

            llm = FakeLLM({"request_type": "X", "request_description": "Y"})
            extractor = extractor_mod.IntakeExtractor(
                llm=llm,
                system_prompt_path=system.as_posix(),
                user_template_path=user.as_posix(),
                temperature=0.01,
                max_tokens=321,
            )
            extractor.extract("No deterministic fields present")

            self.assertEqual(len(llm.calls), 1)
            self.assertEqual(llm.calls[0]["temperature"], 0.01)
            self.assertEqual(llm.calls[0]["max_tokens"], 321)

    def test_enricher_uses_configured_generation_params(self):
        _, enricher_mod = self._load_modules()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            system = root / "system.md"
            user = root / "user.md"
            system.write_text("enrich system", encoding="utf-8")
            user.write_text("{{REQUEST_JSON}}", encoding="utf-8")

            llm = FakeLLM({"signals": []})
            enricher = enricher_mod.IntakeEnricher(
                llm=llm,
                system_prompt_path=system.as_posix(),
                user_template_path=user.as_posix(),
                temperature=0.0,
                max_tokens=654,
            )
            enricher.enrich({"request_name": "abc"})

            self.assertEqual(len(llm.calls), 1)
            self.assertEqual(llm.calls[0]["temperature"], 0.0)
            self.assertEqual(llm.calls[0]["max_tokens"], 654)


if __name__ == "__main__":
    unittest.main()
