import asyncio
import re
import sys
import uuid
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from services.ai_service.rag.embedder import Embedder, get_embedder
from services.shared.database import SessionLocal
from services.shared.models import RagChunk

# The plan specifies 500-token chunks with 100-token overlap. Tokenizers are model-specific,
# so this uses characters as the approximation (Hebrew words are short, so 500 chars is
# roughly 100-150 tokens: small enough to keep each chunk about a single lot or rule).
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
SUFFIXES = {".md", ".txt"}
_NAMESPACE = uuid.UUID("6f1c2d34-5a6b-4c7d-8e9f-0a1b2c3d4e5f")
_URL = re.compile(r"https://[^\s)>]+")


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Sliding window of at most ``size`` chars, cut at whitespace, ``overlap`` chars shared."""
    text = text.strip()
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if cut > start + overlap:
                end = cut
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
        while start < len(text) and not text[start - 1].isspace():
            start += 1  # begin the next chunk on a word boundary
    return chunks


def chunk_id(source: str, index: int) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, f"{source}#{index}")


async def _index(session: AsyncSession, docs_dir: str, embedder: Embedder) -> int:
    root = Path(docs_dir)
    paths = sorted(p for p in root.rglob("*") if p.suffix in SUFFIXES and p.is_file())
    if not paths:
        raise ValueError(f"RAG documents directory contains no supported documents: {root}")
    total = 0
    for path in paths:
        source = path.relative_to(root).as_posix()
        document = path.read_text(encoding="utf-8")
        chunks = chunk_text(document)
        vectors = await embedder.embed(chunks) if chunks else []
        for i, (content, vector) in enumerate(zip(chunks, vectors, strict=True)):
            citations = list(dict.fromkeys(_URL.findall(content)))
            values = {
                "id": chunk_id(source, i),
                "content": content,
                "embedding": vector,
                "source": source,
                "meta": {
                    "chunk_index": i,
                    "sample_content": True,
                    "citations": citations,
                },
            }
            stmt = insert(RagChunk).values(**values)
            await session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[RagChunk.id],
                    set_={k: stmt.excluded[k] for k in ("content", "embedding", "metadata")},
                )
            )
        # Drop chunks left over from a previous, longer version of the same document.
        stale = delete(RagChunk).where(
            RagChunk.source == source,
            RagChunk.id.notin_([chunk_id(source, i) for i in range(len(chunks))]),
        )
        await session.execute(stale)
        total += len(chunks)
    if total == 0:
        raise ValueError(f"RAG documents directory contains no content: {root}")
    await session.commit()
    return total


async def index_documents(
    docs_dir: str, session: AsyncSession | None = None, embedder: Embedder | None = None
) -> int:
    """Chunk, embed and upsert every .md/.txt under docs_dir; returns the chunk count.

    Idempotent: chunk ids derive from (source, chunk index).
    """
    root = Path(docs_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"RAG documents directory does not exist: {root}")
    emb = embedder or get_embedder()
    if session is not None:
        return await _index(session, docs_dir, emb)
    async with SessionLocal() as own:
        return await _index(own, docs_dir, emb)


async def _main(docs_dir: str) -> None:
    count = await index_documents(docs_dir)
    print(f"indexed {count} chunks from {docs_dir}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m services.ai_service.rag.indexer <docs_dir>")
    asyncio.run(_main(sys.argv[1]))
