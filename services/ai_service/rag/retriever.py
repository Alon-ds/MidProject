from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.ai_service.rag.embedder import Embedder, get_embedder
from services.shared.database import SessionLocal
from services.shared.models import RagChunk


@dataclass
class RagChunkOut:
    text: str
    source: str
    score: float  # cosine similarity, 1 - pgvector cosine distance


@dataclass
class RetrievalResult:
    chunks: list[RagChunkOut] = field(default_factory=list)


async def _search(
    session: AsyncSession, query: str, top_k: int, min_score: float | None, embedder: Embedder
) -> RetrievalResult:
    (vector,) = await embedder.embed([query])
    floor = embedder.default_min_score if min_score is None else min_score
    distance = RagChunk.embedding.cosine_distance(vector)
    rows = await session.execute(
        select(RagChunk.content, RagChunk.source, distance.label("distance"))
        .order_by(distance)
        .limit(top_k)
    )
    chunks = [
        RagChunkOut(text=str(c), source=str(s), score=1.0 - float(str(d)))  # type: ignore[arg-type]
        for c, s, d in rows.all()
    ]
    return RetrievalResult(chunks=[c for c in chunks if c.score >= floor])


async def retrieve(
    query: str,
    session: AsyncSession | None = None,
    top_k: int = 5,
    min_score: float | None = None,
    embedder: Embedder | None = None,
) -> RetrievalResult:
    """Top-k chunks by cosine similarity; chunks scoring below ``min_score`` are dropped, so an
    unanswerable question yields an empty result (the agent must then say it does not know)."""
    emb = embedder or get_embedder()
    if session is not None:
        return await _search(session, query, top_k, min_score, emb)
    async with SessionLocal() as own:
        return await _search(own, query, top_k, min_score, emb)
