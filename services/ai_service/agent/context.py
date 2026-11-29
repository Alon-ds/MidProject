import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from services.ai_service.rag.retriever import RetrievalResult

Retriever = Callable[[str], Awaitable[RetrievalResult]]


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
