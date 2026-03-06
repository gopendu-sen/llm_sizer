from __future__ import annotations
from typing import Any, Dict, List, Optional
import chromadb
from chromadb.config import Settings

class ChromaVectorStore:
    def __init__(self, chroma_dir: str, collection: str, distance: str = "cosine"):
        self.collection_name = collection
        self.distance = distance
        self.client = chromadb.PersistentClient(path=chroma_dir, settings=Settings(anonymized_telemetry=False))
        self._open_collection()

    def _open_collection(self) -> None:
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": self.distance},
        )

    def upsert(self, ids: List[str], embeddings: List[List[float]], documents: List[str], metadatas: List[Dict[str, Any]]):
        self.collection.upsert(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)

    def query(self, embedding: List[float], n_results: int = 10, where: Optional[Dict[str, Any]] = None):
        return self.collection.query(query_embeddings=[embedding], n_results=n_results, where=where)

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass
        self._open_collection()

    def count(self) -> int:
        try:
            return int(self.collection.count())
        except Exception:
            return 0
