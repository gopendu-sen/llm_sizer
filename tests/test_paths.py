from __future__ import annotations

import unittest
from pathlib import Path

from sizer_core.utils.paths import infer_base_dir


class InferBaseDirTests(unittest.TestCase):
    def test_uses_explicit_base_dir(self):
        explicit = "~/tmp"
        got = infer_base_dir("configs/app.yml", explicit)
        self.assertEqual(got, Path(explicit).expanduser().resolve().as_posix())

    def test_inferrs_parent_of_configs_dir(self):
        repo_root = Path.cwd().resolve()
        config_path = repo_root / "configs" / "app.yml"
        got = infer_base_dir(config_path.as_posix(), None)
        self.assertEqual(got, repo_root.as_posix())

    def test_falls_back_to_cwd_for_non_standard_path(self):
        got = infer_base_dir("app.yml", None)
        self.assertEqual(got, Path.cwd().resolve().as_posix())


if __name__ == "__main__":
    unittest.main()
