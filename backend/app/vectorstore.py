"""F2 - Qdrant vector store access.

Two collections live here:

* `analyst_docs`   - chunked documents, searched by the retriever agent (F3)
* `analyst_memory` - past Q/A turns, searched by long-term memory (F10)

Two deployment modes, chosen by whether `QDRANT_URL` is set:

* **embedded / local** (default) - `QdrantClient(path=...)` writes to
  `backend/data/qdrant/`. No signup, no server, no credit card.
* **remote** - `QdrantClient(url=..., api_key=...)` against the free cloud tier.

Embedded-mode caveat: Qdrant takes an exclusive lock on the storage directory,
so exactly one process may hold it at a time. Stop the API server before running
ingestion, or point `QDRANT_URL` at a cloud instance to run both at once. This
is enforced by Qdrant itself; `open_client()` turns the raw lock error into an
actionable message.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Iterable, Optional

from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.config import ConfigError, Settings, get_settings
from app.llm import get_embeddings, probe_embedding_dim

# Every client handed out, so `close_clients()` can release the embedded lock.
_open_clients: list[QdrantClient] = []


@lru_cache(maxsize=2)
def get_client(url: str, api_key: str, path: str) -> QdrantClient:
    """Cached Qdrant client. Cached on primitives so `lru_cache` can key on them."""
    if url:
        client = QdrantClient(url=url, api_key=api_key or None, timeout=30)
    else:
        try:
            client = QdrantClient(path=path)
        except RuntimeError as exc:  # storage folder already locked
            raise ConfigError(
                f"Qdrant's local storage at {path} is locked by another process.\n"
                f"  Embedded mode allows one process at a time. Either stop the other "
                f"process (usually the API server), or set QDRANT_URL to a cloud instance."
            ) from exc
    _open_clients.append(client)
    return client


def open_client(settings: Settings | None = None) -> QdrantClient:
    s = settings or get_settings()
    if not s.qdrant_is_remote:
        s.qdrant_path.mkdir(parents=True, exist_ok=True)
    return get_client(s.qdrant_url, s.qdrant_api_key, str(s.qdrant_path))


def collection_exists(client: QdrantClient, name: str) -> bool:
    return client.collection_exists(collection_name=name)


def ensure_collection(
    client: QdrantClient,
    name: str,
    dim: int,
    recreate: bool = False,
) -> None:
    """Create the collection if absent; verify its vector size if present.

    The documented F2 failure mode is a dimension mismatch between the embedding
    model and the collection. A mismatch is raised as a `ConfigError` naming both
    numbers rather than surfacing later as an opaque Qdrant 400.
    """
    if recreate and collection_exists(client, name):
        client.delete_collection(collection_name=name)

    if not collection_exists(client, name):
        client.create_collection(
            collection_name=name,
            vectors_config=qmodels.VectorParams(size=dim, distance=qmodels.Distance.COSINE),
        )
        return

    info = client.get_collection(collection_name=name)
    params = info.config.params.vectors
    existing = params.size if hasattr(params, "size") else params[""].size  # named-vector fallback
    if existing != dim:
        raise ConfigError(
            f"Embedding dimension mismatch for collection '{name}'.\n"
            f"  collection vector size : {existing}\n"
            f"  embedding model output : {dim}\n"
            f"  The embedding model changed since this collection was built. Re-ingest with:\n"
            f"    python -m ingestion.ingest --recreate"
        )


def get_vectorstore(
    collection: Optional[str] = None,
    settings: Settings | None = None,
    create: bool = True,
) -> QdrantVectorStore:
    """Return a `QdrantVectorStore` bound to `collection` (defaults to the docs one)."""
    s = settings or get_settings()
    name = collection or s.collection_docs
    client = open_client(s)
    embeddings = get_embeddings(s)

    if create:
        # Measure the real width instead of trusting the configured constant.
        ensure_collection(client, name, probe_embedding_dim(s))

    return QdrantVectorStore(client=client, collection_name=name, embedding=embeddings)


def count(collection: Optional[str] = None, settings: Settings | None = None) -> int:
    """Number of points in a collection; 0 when it does not exist yet."""
    s = settings or get_settings()
    name = collection or s.collection_docs
    client = open_client(s)
    if not collection_exists(client, name):
        return 0
    return client.count(collection_name=name, exact=True).count


def similarity_search_with_score(
    query: str,
    k: int = 4,
    collection: Optional[str] = None,
    settings: Settings | None = None,
) -> list[tuple[Document, float]]:
    """Top-k chunks with relevance scores. Used by F3 and the F2 smoke test."""
    store = get_vectorstore(collection=collection, settings=settings, create=False)
    return store.similarity_search_with_score(query, k=k)


def add_documents(
    docs: Iterable[Document],
    collection: Optional[str] = None,
    settings: Settings | None = None,
    batch_size: int = 64,
) -> int:
    """Embed and upsert documents; returns the number written."""
    store = get_vectorstore(collection=collection, settings=settings, create=True)
    batch: list[Document] = []
    written = 0
    for doc in docs:
        batch.append(doc)
        if len(batch) >= batch_size:
            store.add_documents(batch)
            written += len(batch)
            batch = []
    if batch:
        store.add_documents(batch)
        written += len(batch)
    return written


def close_clients() -> None:
    """Close cached clients and drop the cache.

    In embedded mode this is what releases the storage lock, so scripts that
    ingest and then hand off to another process must call it.
    """
    for client in _open_clients:
        try:
            client.close()
        except Exception:  # noqa: BLE001 - closing must never raise
            pass
    _open_clients.clear()
    get_client.cache_clear()
