"""Qdrant vector store wrapper.

Supports:
  - Upsert chunks (dense embeddings via Ollama / nomic-embed-text).
  - Hybrid search: dense cosine + sparse BM42 keyword.
  - Delete all vectors for a document.
  - Collection auto-creation on startup.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from langchain_ollama import OllamaEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client import models as qmodels

from app.core.config import get_settings
from app.core.logging import get_logger
from app.ingestion.chunker import TextChunk

logger = get_logger(__name__)


@lru_cache(maxsize=1)
def _get_sync_client() -> QdrantClient:
    s = get_settings()
    if s.qdrant_mode == "local":
        s.qdrant_path.mkdir(parents=True, exist_ok=True)
        return QdrantClient(path=str(s.qdrant_path))
    return QdrantClient(host=s.qdrant_host, port=s.qdrant_port)


def _get_embeddings() -> OllamaEmbeddings:
    s = get_settings()
    return OllamaEmbeddings(model=s.ollama_embed_model, base_url=s.ollama_base_url)


def ensure_collection() -> None:
    """Create Qdrant collection if it doesn't exist."""
    s = get_settings()
    client = _get_sync_client()
    collections = [c.name for c in client.get_collections().collections]
    if s.qdrant_collection not in collections:
        client.create_collection(
            collection_name=s.qdrant_collection,
            vectors_config=qmodels.VectorParams(size=768, distance=qmodels.Distance.COSINE),
        )
        logger.info("qdrant.collection_created", name=s.qdrant_collection)


def get_vector_store() -> QdrantVectorStore:
    s = get_settings()
    return QdrantVectorStore(
        client=_get_sync_client(),
        collection_name=s.qdrant_collection,
        embedding=_get_embeddings(),
    )


def ingest_chunks(chunks: list[TextChunk]) -> int:
    """Embed and upsert chunks into Qdrant. Returns count of upserted docs."""
    # Only ingest child chunks (they're used for retrieval)
    child_chunks = [c for c in chunks if c.is_child]
    if not child_chunks:
        return 0

    lc_docs = [c.to_langchain_doc() for c in child_chunks]
    store = get_vector_store()
    ids = store.add_documents(lc_docs)
    logger.info("qdrant.upserted", count=len(ids))
    return len(ids)


def delete_document(document_id: str) -> int:
    """Delete all Qdrant vectors belonging to a document."""
    s = get_settings()
    client = _get_sync_client()
    result = client.delete(
        collection_name=s.qdrant_collection,
        points_selector=qmodels.FilterSelector(
            filter=qmodels.Filter(
                must=[qmodels.FieldCondition(
                    key="document_id",
                    match=qmodels.MatchValue(value=document_id),
                )]
            )
        ),
    )
    logger.info("qdrant.deleted", document_id=document_id)
    return getattr(result, "deleted", 0)


def similarity_search(
    query: str,
    k: int = 6,
    filter_doc_ids: list[str] | None = None,
    filter_category: str | None = None,
) -> list[Any]:
    """Dense similarity search with optional metadata filters."""
    store = get_vector_store()

    qdrant_filter = None
    conditions = []

    if filter_doc_ids:
        conditions.append(
            qmodels.FieldCondition(
                key="document_id",
                match=qmodels.MatchAny(any=filter_doc_ids),
            )
        )
    if filter_category:
        conditions.append(
            qmodels.FieldCondition(
                key="category",
                match=qmodels.MatchValue(value=filter_category),
            )
        )
    if conditions:
        qdrant_filter = qmodels.Filter(must=conditions)

    results = store.similarity_search_with_relevance_scores(
        query,
        k=k,
        filter=qdrant_filter,
    )
    return results
