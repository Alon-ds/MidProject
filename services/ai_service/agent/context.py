import uuid
from dataclasses import dataclass
from typing import Protocol

import httpx

from services.ai_service.rag.retriever import RetrievalResult


class Retriever(Protocol):
    async def __call__(
        self,
        query: str,
        source_prefix: str | None = None,
        require_citations: bool = False,
    ) -> RetrievalResult: ...


@dataclass
class AgentContext:
    """Per-request identity and wiring.

    Tools read the caller's token from here, never from LLM-supplied arguments, and forward it
    on every downstream call so the downstream services enforce authorization.
    """

    authorization: str
    user_id: uuid.UUID
    transport: httpx.AsyncBaseTransport | None = None
    retriever: Retriever | None = None
