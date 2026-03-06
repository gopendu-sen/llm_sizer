from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any, Optional

def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()

class DiskCache:
    def __init__(self, root_dir: str, enabled: bool = True):
        self.root = Path(root_dir)
        self.enabled = enabled
        self.root.mkdir(parents=True, exist_ok=True)

    def get(self, key: str) -> Optional[Any]:
        if not self.enabled:
            return None
        p = self.root / f"{_hash_key(key)}.json"
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def set(self, key: str, value: Any) -> None:
        if not self.enabled:
            return
        p = self.root / f"{_hash_key(key)}.json"
        p.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
