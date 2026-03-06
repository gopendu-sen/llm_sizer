from __future__ import annotations

from pathlib import Path


def infer_base_dir(config_path: str, base_dir: str | None) -> str:
    if base_dir:
        return Path(base_dir).expanduser().resolve().as_posix()
    cfg = Path(config_path).expanduser().resolve()
    if cfg.parent.name == "configs":
        return cfg.parent.parent.as_posix()
    return Path.cwd().resolve().as_posix()
