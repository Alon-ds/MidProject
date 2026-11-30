import hashlib
import math
import re
from typing import Protocol

import httpx

from services.shared.config import settings

EMBEDDING_DIM = 1024
VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"
VOYAGE_MODEL = "voyage-multilingual-2"

_TOKEN = re.compile(r"\w+", re.UNICODE)
# Very frequent Hebrew function words carry no topical signal for the hashing embedder.
_STOPWORDS = frozenset(
    "\u05de\u05d4 \u05de\u05d9 \u05d0\u05d9\u05da \u05db\u05de\u05d4 \u05d0\u05d9\u05e4\u05d4 \u05d4\u05d0\u05dd \u05e9\u05dc \u05d0\u05ea \u05e2\u05dc \u05e2\u05dd \u05d0\u05dc \u05d0\u05d5 \u05d2\u05dd \u05d6\u05d4 \u05d6\u05d5 \u05d4\u05d5\u05d0 \u05d4\u05d9\u05d0 \u05d9\u05e9 \u05d0\u05d9\u05df \u05dc\u05d0 \u05db\u05dc \u05de\u05df \u05de \u05d1 \u05dc \u05d5 \u05e9 \u05db\u05d9".split()
)
_NGRAM_SIZES = (2, 3, 4)
_WORD_WEIGHT = 2.0


class Embedder(Protocol):
    #: Cosine-similarity floor below which a retrieved chunk is treated as "no answer".
    default_min_score: float

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


def _bucket(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    sign = 1.0 if (value >> 63) & 1 else -1.0
    return value % EMBEDDING_DIM, sign


class HashingEmbedder:
    """Offline, deterministic embedder: signed character n-gram hashing into 1024 dims.

    Works on Hebrew (and any \\w text) with no model download; prefixes attached to a word
    (\u05d1/\u05d4/\u05dc...) still share n-grams with the bare word.
    """

    default_min_score = 0.3

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * EMBEDDING_DIM
        for token in _TOKEN.findall(text.lower()):
            if token in _STOPWORDS:
                continue
            padded = f"<{token}>"
            idx, sign = _bucket("w:" + token)
            vec[idx] += sign * _WORD_WEIGHT
            for n in _NGRAM_SIZES:
                for i in range(len(padded) - n + 1):
                    idx, sign = _bucket(padded[i : i + n])
                    vec[idx] += sign
        norm = math.sqrt(sum(x * x for x in vec))
        return [x / norm for x in vec] if norm else vec

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


class VoyageEmbedder:
    """voyage-multilingual-2 (1024 dims) over HTTP."""

    default_min_score = 0.5
    _BATCH = 64

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        async with httpx.AsyncClient(timeout=30) as client:
            for i in range(0, len(texts), self._BATCH):
                resp = await client.post(
                    VOYAGE_URL,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json={"input": texts[i : i + self._BATCH], "model": VOYAGE_MODEL},
                )
                resp.raise_for_status()
                data = sorted(resp.json()["data"], key=lambda d: d["index"])
                out.extend(d["embedding"] for d in data)
        return out


def get_embedder() -> Embedder:
    if settings.VOYAGE_API_KEY:
        return VoyageEmbedder(settings.VOYAGE_API_KEY)
    return HashingEmbedder()
