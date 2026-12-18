"""ChromaDB-backed knowledge base. Past reports are stored here and retrieved by the Research agent.

Fully optional: if ChromaDB is disabled, missing or unreachable, every method degrades to a no-op.
"""
import logging
from functools import lru_cache

from .config import settings

logger = logging.getLogger(__name__)


class VectorStore:
    def __init__(self) -> None:
        self._col = None
        if not settings.vector_store_enabled:
            logger.info("Vector store disabled")
            return
        try:
            import chromadb

            if settings.chroma_host:
                client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)
            else:
                client = chromadb.PersistentClient(path=settings.chroma_path)
            self._col = client.get_or_create_collection("ops_knowledge")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Vector store unavailable, continuing without it: %s", exc)

    @property
    def available(self) -> bool:
        return self._col is not None

    def add(self, doc_id: str, text: str, metadata: dict | None = None) -> None:
        if not self._col:
            return
        try:
            self._col.upsert(ids=[doc_id], documents=[text], metadatas=[metadata or {"source": "report"}])
        except Exception as exc:  # noqa: BLE001
            logger.warning("Vector store add failed: %s", exc)

    def query(self, text: str, n: int = 3) -> list[dict]:
        if not self._col:
            return []
        try:
            count = self._col.count()
            if count == 0:
                return []
            res = self._col.query(query_texts=[text], n_results=min(n, count))
            ids, docs = res["ids"][0], res["documents"][0]
            return [{"id": i, "text": d} for i, d in zip(ids, docs)]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Vector store query failed: %s", exc)
            return []


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStore:
    return VectorStore()
