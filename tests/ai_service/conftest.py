import uuid
from collections.abc import AsyncGenerator

import pytest

from services.ai_service.agent.context import AgentContext
from services.ai_service.rag.retriever import RagChunkOut, RetrievalResult
from tests.ai_service.fakes import MockServices

BEARER = "Bearer test-token-abc"


@pytest.fixture
def mock_services() -> MockServices:
    return MockServices()


async def fake_retriever(
    query: str,
    source_prefix: str | None = None,
    require_citations: bool = False,
) -> RetrievalResult:
    return RetrievalResult(
        chunks=[
            RagChunkOut(
                text="\u05d7\u05e0\u05d9\u05d5\u05df \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3: \u05e4\u05ea\u05d5\u05d7 24/7. \u05ea\u05e2\u05e8\u05d9\u05e3 \u05d9\u05d5\u05dd 12 \u05e9\u05f4\u05d7 \u05dc\u05e9\u05e2\u05d4.",
                source="lots.md",
                score=0.8,
            )
        ]
    )


@pytest.fixture
async def ctx(mock_services: MockServices) -> AsyncGenerator[AgentContext]:
    yield AgentContext(
        authorization=BEARER,
        user_id=uuid.uuid4(),
        transport=mock_services.transport,
        retriever=fake_retriever,
    )
