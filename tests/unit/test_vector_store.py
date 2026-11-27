from __future__ import annotations

from langchain_core.embeddings import Embeddings

from app.core.config import Settings
from app.ingestion import vector_store


class FixedEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * 768 for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [0.0] * 768


def test_ensure_collection_uses_persistent_local_qdrant(tmp_path, monkeypatch):
    settings = Settings(qdrant_path=tmp_path, qdrant_mode="local")
    monkeypatch.setattr(vector_store, "get_settings", lambda: settings)
    monkeypatch.setattr(vector_store, "_get_embeddings", FixedEmbeddings)
    vector_store._get_sync_client.cache_clear()

    try:
        vector_store.ensure_collection()

        assert vector_store._get_sync_client().collection_exists("doc_intelligence")
        assert vector_store.get_vector_store().client is vector_store._get_sync_client()
        vector_store._get_sync_client().close()
        vector_store._get_sync_client.cache_clear()
        assert vector_store._get_sync_client().collection_exists("doc_intelligence")
    finally:
        vector_store._get_sync_client().close()
        vector_store._get_sync_client.cache_clear()
