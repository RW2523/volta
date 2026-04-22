"""Qdrant `knowledge_chunks` collection (`architecture.md` §11.2)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.models import FieldCondition, Filter, MatchValue

logger = logging.getLogger(__name__)

COLLECTION = "knowledge_chunks"


def build_qdrant_client(url: str | None) -> QdrantClient | None:
    if not url:
        return None
    u = url.strip()
    if u in {":memory:", "memory"}:
        return QdrantClient(path=":memory:")
    return QdrantClient(url=u)


def ensure_knowledge_collection(client: QdrantClient, *, vector_size: int) -> None:
    names = {c.name for c in client.get_collections().collections}
    if COLLECTION in names:
        return
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=rest.VectorParams(size=vector_size, distance=rest.Distance.COSINE),
    )
    logger.info("created qdrant collection=%s dim=%s", COLLECTION, vector_size)


def delete_document_points(client: QdrantClient, document_id: uuid.UUID) -> None:
    client.delete(
        collection_name=COLLECTION,
        points_selector=Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=str(document_id)),
                )
            ]
        ),
    )


def upsert_chunks(
    client: QdrantClient,
    *,
    document_id: uuid.UUID,
    document_name: str,
    vectors: list[list[float]],
    payloads: list[dict[str, Any]],
    point_ids: list[uuid.UUID],
) -> None:
    if len(vectors) != len(payloads) or len(vectors) != len(point_ids):
        raise ValueError("vectors, payloads, point_ids length mismatch")
    points = [
        rest.PointStruct(id=str(pid), vector=vec, payload=payload)
        for pid, vec, payload in zip(point_ids, vectors, payloads, strict=True)
    ]
    client.upsert(collection_name=COLLECTION, points=points)


def search_chunks(
    client: QdrantClient,
    *,
    query_vector: list[float],
    limit: int = 8,
) -> list[rest.ScoredPoint]:
    res = client.search(
        collection_name=COLLECTION,
        query_vector=query_vector,
        limit=limit,
        with_payload=True,
    )
    return list(res)
