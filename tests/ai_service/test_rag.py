from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.ai_service.rag.embedder import EMBEDDING_DIM, HashingEmbedder, get_embedder
from services.ai_service.rag.indexer import chunk_text, index_documents
from services.ai_service.rag.retriever import retrieve
from services.shared.config import settings
from services.shared.models import RagChunk

CORPUS = Path(__file__).resolve().parents[2] / "docs" / "rag"


async def test_hashing_embedder_is_deterministic_normalized_and_1024d() -> None:
    e = HashingEmbedder()
    a, b = await e.embed(["חניון דיזנגוף", "חניון דיזנגוף"])
    assert a == b and len(a) == EMBEDDING_DIM == 1024
    assert abs(sum(x * x for x in a) - 1.0) < 1e-6


async def test_hashing_embedder_similar_text_scores_higher() -> None:
    e = HashingEmbedder()
    q, close, far = await e.embed(["שעות פעילות דיזנגוף", "חניון דיזנגוף פתוח", "xyz qwerty"])
    dot = lambda u, v: sum(x * y for x, y in zip(u, v, strict=True))  # noqa: E731
    assert dot(q, close) > dot(q, far)


def test_get_embedder_picks_voyage_only_with_key(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "VOYAGE_API_KEY", "")
    assert isinstance(get_embedder(), HashingEmbedder)
    monkeypatch.setattr(settings, "VOYAGE_API_KEY", "k")
    assert type(get_embedder()).__name__ == "VoyageEmbedder"


def test_chunking_respects_size_and_overlap() -> None:
    text = " ".join(f"מילה{i}" for i in range(400))
    chunks = chunk_text(text, size=500, overlap=100)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    assert chunks[0][-30:].split()[-1] in chunks[1]  # overlap carries text over
    assert chunk_text("קצר", size=500, overlap=100) == ["קצר"]
    assert chunk_text("   ", size=500, overlap=100) == []


async def test_rag_returns_source_for_tariff_question(db_session: AsyncSession) -> None:
    await index_documents(str(CORPUS), session=db_session)
    result = await retrieve("מה שעות הפעילות של חניון דיזנגוף?", session=db_session)
    assert len(result.chunks) > 0
    assert any("דיזנגוף" in chunk.text for chunk in result.chunks)
    assert all(chunk.source.endswith(".md") for chunk in result.chunks)
    assert result.chunks[0].score >= result.chunks[-1].score


async def test_rag_no_result_returns_unknown(db_session: AsyncSession) -> None:
    await index_documents(str(CORPUS), session=db_session)
    result = await retrieve("מה מחיר חניון שלא קיים בכלל?", session=db_session)
    assert result.chunks == []


async def test_reindexing_does_not_duplicate(db_session: AsyncSession) -> None:
    first = await index_documents(str(CORPUS), session=db_session)
    second = await index_documents(str(CORPUS), session=db_session)
    count = await db_session.scalar(select(func.count()).select_from(RagChunk))
    assert first == second == count > 0


async def test_reindexing_removes_chunks_that_no_longer_exist(
    db_session: AsyncSession, tmp_path: Path
) -> None:
    doc = tmp_path / "a.md"
    doc.write_text("\n\n".join(f"פסקה {i} " + "מילה " * 80 for i in range(6)), encoding="utf-8")
    await index_documents(str(tmp_path), session=db_session)
    before = await db_session.scalar(select(func.count()).select_from(RagChunk))
    doc.write_text("קצר", encoding="utf-8")
    await index_documents(str(tmp_path), session=db_session)
    after = await db_session.scalar(select(func.count()).select_from(RagChunk))
    assert before and before > 1 and after == 1
