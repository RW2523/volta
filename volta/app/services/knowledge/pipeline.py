"""Ingestion orchestration: parse → chunk → embed → Qdrant + Postgres mirror."""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.db.models import DocumentChunkRow
from app.repositories.documents import DocumentRepository
from app.services.knowledge.chunking import semantic_chunks_from_blocks, snippet_for_chunk
from app.services.knowledge.embed import KnowledgeEmbedder, build_embedder
from app.services.knowledge.parse import parse_document
from app.services.knowledge.qdrant_store import delete_document_points, ensure_knowledge_collection, upsert_chunks
from app.services.knowledge.validation import normalized_extension

logger = logging.getLogger(__name__)


def _token_estimate(text: str) -> int:
    return max(1, len(text) // 4)


async def ingest_document(
    session: AsyncSession,
    settings: Settings,
    qdrant_client: object | None,
    embedder: KnowledgeEmbedder | None,
    document_id: uuid.UUID,
) -> None:
    """
    Parse file on disk, chunk, embed, mirror rows, upsert vectors.
    Caller commits or rolls back the session after this returns.
    """
    drepo = DocumentRepository(session)
    doc = await drepo.get(document_id)
    if doc is None:
        return
    root = Path(settings.documents_base_path).resolve()
    abs_path = (root / doc.storage_relpath).resolve()
    try:
        abs_path.relative_to(root)
    except ValueError:
        await drepo.set_status(document_id, "error", error_message="Invalid storage path.")
        return
    if not abs_path.is_file():
        await drepo.set_status(document_id, "error", error_message="Stored file missing.")
        return

    ext = normalized_extension(doc.original_filename)
    embedder = embedder or build_embedder(settings)

    await drepo.set_status(document_id, "parsing", error_message=None)
    await session.flush()

    blocks = await asyncio.to_thread(parse_document, abs_path, ext)
    await drepo.set_status(document_id, "chunking")
    await session.flush()

    text_chunks = semantic_chunks_from_blocks(blocks)
    await drepo.delete_all_chunks(document_id)
    await session.flush()

    if qdrant_client is not None:
        await asyncio.to_thread(delete_document_points, qdrant_client, document_id)

    await drepo.set_status(document_id, "embedding")
    await session.flush()

    texts = [c.text for c in text_chunks]
    vectors = await embedder.embed_texts(texts) if texts else []

    chunk_rows: list[DocumentChunkRow] = []
    payloads: list[dict] = []
    point_ids: list[uuid.UUID] = []

    for i, (tc, vec) in enumerate(zip(text_chunks, vectors, strict=True)):
        pid = uuid.uuid4()
        snip = snippet_for_chunk(tc.text)
        bbox_val = tc.bbox if isinstance(tc.bbox, (dict, list)) or tc.bbox is None else None
        chunk_rows.append(
            DocumentChunkRow(
                id=pid,
                document_id=document_id,
                chunk_index=i,
                text=tc.text,
                page_number=tc.page_number,
                section_title=tc.section_title,
                char_start=tc.char_start,
                char_end=tc.char_end,
                snippet=snip,
                page_anchor=tc.page_anchor,
                bbox=bbox_val,
                token_count=_token_estimate(tc.text),
                qdrant_point_id=str(pid),
            )
        )
        payloads.append(
            {
                "document_id": str(document_id),
                "document_name": doc.original_filename,
                "chunk_index": i,
                "text": tc.text,
                "page_number": tc.page_number,
                "section_title": tc.section_title,
                "snippet": snip,
                "char_start": tc.char_start,
                "char_end": tc.char_end,
                "page_anchor": tc.page_anchor,
                "bbox": bbox_val,
                "token_count": _token_estimate(tc.text),
            }
        )
        point_ids.append(pid)

    await drepo.insert_chunks(chunk_rows)

    if qdrant_client is not None and vectors:
        await asyncio.to_thread(ensure_knowledge_collection, qdrant_client, vector_size=embedder.dim)
        await asyncio.to_thread(
            upsert_chunks,
            qdrant_client,
            document_id=document_id,
            document_name=doc.original_filename,
            vectors=vectors,
            payloads=payloads,
            point_ids=point_ids,
        )

    await drepo.set_status(document_id, "ready", error_message=None, chunk_count=len(chunk_rows))
    await session.flush()
    logger.info("ingestion complete document_id=%s chunks=%s", document_id, len(chunk_rows))


async def run_ingestion_background(
    factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    qdrant_client: object | None,
    document_id: uuid.UUID,
) -> None:
    embedder = build_embedder(settings)
    async with factory() as session:
        try:
            await ingest_document(session, settings, qdrant_client, embedder, document_id)
            await session.commit()
        except Exception as e:
            logger.exception("ingestion failed document_id=%s", document_id)
            await session.rollback()
            async with factory() as s2:
                async with s2.begin():
                    await DocumentRepository(s2).set_status(
                        document_id, "error", error_message=str(e)[:4000]
                    )
