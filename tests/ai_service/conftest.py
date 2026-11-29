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


async def fake_retriever(query: str) -> RetrievalResult:
    return RetrievalResult(
        chunks=[
            RagChunkOut(
                text="חניון דיזנגוף: פתוח 24/7. תעריף יום 12 ש״ח לשעה.",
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
