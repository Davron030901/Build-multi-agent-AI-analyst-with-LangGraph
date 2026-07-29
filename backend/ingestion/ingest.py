"""F2 - Ingestion: load documents -> chunk -> embed -> upsert into Qdrant.

Run:
    python -m ingestion.ingest                # incremental (skips if populated)
    python -m ingestion.ingest --recreate     # drop the collection and rebuild
    python -m ingestion.ingest --query "why did customers churn in Q3 2025?"

The `--query` form is the F2 "Done when" smoke test: it prints the top-k chunks
returned for a sanity-check question so a human can see retrieval works.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import DOCS_DIR, get_settings
from app.llm import probe_embedding_dim
from app.vectorstore import (
    add_documents,
    close_clients,
    count,
    ensure_collection,
    open_client,
    similarity_search_with_score,
)

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


def load_documents(docs_dir: Path | None = None) -> list[Document]:
    """Read every .md / .txt file under `docs_dir` into a Document.

    Metadata carries `source` (filename) and `title` (first H1 or the stem), so
    the frontend can attribute each retrieved chunk to a real file (F13).
    """
    directory = Path(docs_dir or DOCS_DIR)
    if not directory.exists():
        raise FileNotFoundError(f"Document directory not found: {directory}")

    docs: list[Document] = []
    for path in sorted(directory.glob("**/*")):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8")
        title = path.stem
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        docs.append(
            Document(
                page_content=text,
                metadata={"source": path.name, "title": title, "path": str(path)},
            )
        )

    if not docs:
        raise FileNotFoundError(f"No .md/.txt documents found in {directory}")
    return docs


def chunk_documents(docs: list[Document]) -> list[Document]:
    """Split into overlapping chunks (spec: size 1000, overlap 150)."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n## ", "\n### ", "\n\n", "\n", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    for i, chunk in enumerate(chunks):
        chunk.metadata["chunk_id"] = i
    return chunks


def ingest(recreate: bool = False, quiet: bool = False) -> int:
    """Full pipeline. Returns the number of chunks in the collection afterwards."""
    settings = get_settings()
    settings.require_llm()

    client = open_client(settings)

    # Measure the true embedding width before creating the collection - a
    # mismatch here is F2's documented failure mode.
    dim = probe_embedding_dim(settings)
    if not quiet:
        print(f"embedding model : {settings.embedding_model} -> dim {dim}")
        if settings.embedding_dim and settings.embedding_dim != dim:
            print(
                f"  note: EMBEDDING_DIM in .env says {settings.embedding_dim}; "
                f"using the measured value {dim}."
            )

    ensure_collection(client, settings.collection_docs, dim, recreate=recreate)

    existing = count(settings.collection_docs, settings)
    if existing and not recreate:
        if not quiet:
            print(f"collection '{settings.collection_docs}' already holds {existing} chunks.")
            print("  pass --recreate to rebuild from scratch.")
        return existing

    docs = load_documents()
    chunks = chunk_documents(docs)
    if not quiet:
        print(f"loaded          : {len(docs)} documents -> {len(chunks)} chunks "
              f"(size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP})")

    written = add_documents(chunks, settings.collection_docs, settings)
    total = count(settings.collection_docs, settings)
    if not quiet:
        print(f"upserted        : {written} chunks -> collection '{settings.collection_docs}' "
              f"(total {total})")
    return total


def smoke_query(question: str, k: int = 4) -> None:
    """F2 'Done when': a similarity search returns relevant chunks."""
    results = similarity_search_with_score(question, k=k)
    print(f"\nQuery: {question!r}")
    print(f"Top {len(results)} chunks:\n" + "-" * 78)
    for rank, (doc, score) in enumerate(results, start=1):
        source = doc.metadata.get("source", "?")
        title = doc.metadata.get("title", "?")
        body = " ".join(doc.page_content.split())
        preview = body[:280] + ("..." if len(body) > 280 else "")
        print(f"[{rank}] score={score:.4f}  {source}  ({title})")
        print(f"    {preview}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest documents into Qdrant (F2)")
    parser.add_argument("--recreate", action="store_true", help="drop and rebuild the collection")
    parser.add_argument("--query", type=str, default=None, help="run a similarity-search smoke test")
    parser.add_argument("--k", type=int, default=4, help="top-k for --query")
    args = parser.parse_args()

    try:
        ingest(recreate=args.recreate)
        if args.query:
            smoke_query(args.query, k=args.k)
    finally:
        close_clients()  # release the embedded-mode storage lock
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
