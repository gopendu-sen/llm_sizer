from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from tests._stubs import fresh_import, install_requests_stub, install_yaml_stub


class FakeLLM:
    def __init__(self):
        self.calls = []

    def chat_json(self, system, user, temperature=0.2, max_tokens=900):
        self.calls.append({"system": system, "user": user, "temperature": temperature, "max_tokens": max_tokens})
        return {
            "predicted_size": "S",
            "probabilities": {"S": 2, "M": 1},
            "out_of_scope": False,
        }


class LLMClassifierTests(unittest.TestCase):
    def _load_module(self):
        install_requests_stub([])
        install_yaml_stub(return_value={"rubric": {"title": "Test Rubric"}})
        for mod_name in [
            "sizer_core.llm.openai_compat",
            "sizer_core.rubric.render",
            "sizer_core.classify.classifier",
        ]:
            if mod_name in sys.modules:
                del sys.modules[mod_name]
        return fresh_import("sizer_core.classify.classifier")

    def test_classify_is_bound_and_normalizes_probabilities(self):
        mod = self._load_module()
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            system_path = tdp / "system.md"
            user_path = tdp / "user.md"
            rubric_path = tdp / "rubric.md"
            system_path.write_text("SYSTEM", encoding="utf-8")
            user_path.write_text("RUBRIC={{RUBRIC}}\nEXAMPLES={{EXAMPLES}}\nNEW={{NEW_JSON}}", encoding="utf-8")
            rubric_path.write_text("FALLBACK RUBRIC", encoding="utf-8")

            llm = FakeLLM()
            clf = mod.LLMClassifier(
                llm=llm,
                system_prompt_path=system_path.as_posix(),
                user_template_path=user_path.as_posix(),
                rubric_snippet_path=rubric_path.as_posix(),
                cache=None,
            )

            # Regression check for the earlier indentation bug.
            self.assertTrue(callable(getattr(clf, "set_rubric_yaml", None)))
            self.assertTrue(callable(getattr(clf, "classify", None)))

            out = clf.classify(
                "C1",
                {"request": {"name": "x"}},
                [{"record_id": "R1", "label_size": "S", "short_description": "desc", "signals": ["sig"]}],
                0.2,
                900,
            )
            self.assertAlmostEqual(out["probabilities"]["S"], 2 / 3, places=6)
            self.assertAlmostEqual(out["probabilities"]["M"], 1 / 3, places=6)
            self.assertEqual(len(llm.calls), 1)

            rubric_yaml = tdp / "rubric.yml"
            rubric_yaml.write_text("rubric:\n  title: Example\n", encoding="utf-8")
            clf.set_rubric_yaml(rubric_yaml.as_posix())
            self.assertIn("Test Rubric", clf.rubric)


if __name__ == "__main__":
    unittest.main()
