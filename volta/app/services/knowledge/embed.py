"""Embedding port: BGE-M3 target; local stub for CI (`architecture.md` §3.4)."""

from __future__ import annotations

import hashlib
import math
from typing import Protocol, runtime_checkable

import httpx


@runtime_checkable
class KnowledgeEmbedder(Protocol):
    dim: int

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


def _normalize(v: list[float]) -> list[float]:
    s = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / s for x in v]


class HashStubEmbedder:
    """Deterministic pseudo-vectors (same dim as BGE-M3 dense) for tests / degraded mode."""

    dim = 1024

    def _vec(self, text: str) -> list[float]:
        buf = hashlib.sha256(text.encode("utf-8")).digest()
        out: list[float] = []
        while len(out) < self.dim:
            buf = hashlib.sha256(buf).digest()
            for j in range(0, len(buf) - 3, 4):
                if len(out) >= self.dim:
                    break
                w = int.from_bytes(buf[j : j + 4], "big") / float(2**32 - 1)
                out.append(w * 2.0 - 1.0)
        return _normalize(out)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


class HttpEmbedder:
    """Optional remote embedder (`embedder_service_url` in settings)."""

    def __init__(self, base_url: str, dim: int = 1024) -> None:
        self._url = base_url.rstrip("/")
        self.dim = dim

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        async with httpx.AsyncClient(timeout=120.0) as client:
            r = await client.post(f"{self._url}/embed", json={"texts": texts})
            r.raise_for_status()
            data = r.json()
            vecs = data.get("vectors") or data.get("embeddings")
            if not isinstance(vecs, list):
                raise RuntimeError("embedder response missing vectors")
            return [list(map(float, v)) for v in vecs]


def build_embedder(settings) -> KnowledgeEmbedder:
    if settings.embedder_service_url:
        return HttpEmbedder(settings.embedder_service_url, dim=settings.knowledge_embedding_dim)
    return HashStubEmbedder()
