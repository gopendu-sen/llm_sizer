from __future__ import annotations

import importlib
import sys
import types
from typing import Any, Iterable, List


class FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self) -> Any:
        return self._payload


class RequestsStub(types.ModuleType):
    def __init__(self, responses: Iterable[Any]):
        super().__init__("requests")
        self._responses = list(responses)
        self.calls: List[dict] = []

    def post(self, url: str, headers: dict | None = None, json: Any | None = None, timeout: int | None = None):
        if not self._responses:
            raise AssertionError("No stubbed response left for requests.post")
        self.calls.append({"url": url, "headers": headers or {}, "json": json, "timeout": timeout})
        return FakeResponse(self._responses.pop(0))


def install_requests_stub(responses: Iterable[Any]) -> RequestsStub:
    stub = RequestsStub(responses)
    sys.modules["requests"] = stub
    return stub


def install_yaml_stub(return_value: Any | None = None) -> None:
    yaml_mod = types.ModuleType("yaml")
    yaml_mod.safe_load = lambda _text: return_value if return_value is not None else {}
    sys.modules["yaml"] = yaml_mod


def install_chromadb_stub() -> None:
    chromadb_mod = types.ModuleType("chromadb")
    config_mod = types.ModuleType("chromadb.config")

    class Settings:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class PersistentClient:
        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs

        def get_or_create_collection(self, name: str, metadata: dict | None = None):
            return types.SimpleNamespace(name=name, metadata=metadata or {})

    chromadb_mod.PersistentClient = PersistentClient
    config_mod.Settings = Settings
    sys.modules["chromadb"] = chromadb_mod
    sys.modules["chromadb.config"] = config_mod


def fresh_import(module_name: str):
    importlib.invalidate_caches()
    if module_name in sys.modules:
        del sys.modules[module_name]
    return importlib.import_module(module_name)

