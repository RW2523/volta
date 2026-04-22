from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app.db.models import DocumentChunkRow, DocumentRow
from app.deps import ActorDep, DbSessionDep, SensitiveOperationDep, SettingsDep
from app.repositories.audit import AuditRepository
from app.repositories.documents import DocumentRepository
from app.services.knowledge.embed import build_embedder
from app.services.knowledge.paths import build_storage_relpath, sanitize_filename
from app.services.knowledge.pipeline import run_ingestion_background
from app.services.knowledge.qdrant_store import COLLECTION, delete_document_points, search_chunks
from app.services.knowledge.validation import assert_allowed_file, assert_upload_size

router = APIRouter(prefix="/knowledge")


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    storage_relpath: str
    mime_type: str | None
    size_bytes: int
    status: str
    error_message: str | None
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class DocumentChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    chunk_index: int
    text: str
    page_number: int | None
    section_title: str | None
    char_start: int | None
    char_end: int | None
    snippet: str | None
    page_anchor: str | None
    bbox: dict[str, Any] | list[Any] | None
    token_count: int | None
    qdrant_point_id: str | None
    created_at: datetime


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4096)
    limit: int = Field(default=8, ge=1, le=50)


class SearchHitOut(BaseModel):
    score: float
    document_id: str
    document_name: str | None = None
    chunk_index: int | None = None
    text: str | None = None
    snippet: str | None = None
    page_number: int | None = None
    section_title: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    page_anchor: str | None = None
    bbox: dict[str, Any] | list[Any] | None = None
    token_count: int | None = None


class SearchResponse(BaseModel):
    hits: list[SearchHitOut]
    collection: str = COLLECTION


def _qdrant(request: Request):
    c = getattr(request.app.state, "qdrant_client", None)
    if c is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store is not configured (set QDRANT_URL).",
        )
    return c


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    db: DbSessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> DocumentRow:
    if getattr(request.app.state, "async_session_factory", None) is None:
        raise HTTPException(status_code=503, detail="Database not configured")
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    assert_allowed_file(file.filename)
    safe = sanitize_filename(file.filename)
    doc_id = uuid.uuid4()
    rel = build_storage_relpath(doc_id, safe)

    root = Path(settings.documents_base_path)
    root.mkdir(parents=True, exist_ok=True)
    dest_dir = root / str(doc_id)
    dest_dir.mkdir(exist_ok=True)
    dest_path = dest_dir / safe

    total = 0
    try:
        with dest_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                assert_upload_size(total, settings.knowledge_max_upload_bytes)
                out.write(chunk)
    except Exception:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        if dest_dir.exists() and not any(dest_dir.iterdir()):
            dest_dir.rmdir()
        raise

    assert_upload_size(total, settings.knowledge_max_upload_bytes)
    mime = file.content_type

    repo = DocumentRepository(db)
    row = await repo.create(
        document_id=doc_id,
        original_filename=file.filename,
        storage_relpath=rel,
        mime_type=mime,
        size_bytes=total,
    )
    await db.commit()
    await db.refresh(row)

    factory = request.app.state.async_session_factory
    qdrant = getattr(request.app.state, "qdrant_client", None)
    background_tasks.add_task(run_ingestion_background, factory, settings, qdrant, doc_id)

    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="knowledge.upload",
        target_type="document",
        target_id=str(doc_id),
        details={"filename": file.filename, "size_bytes": total},
    )
    await db.commit()
    return row


@router.get("/documents", response_model=list[DocumentOut])
async def list_documents(db: DbSessionDep, limit: int = 50, offset: int = 0) -> list[DocumentRow]:
    repo = DocumentRepository(db)
    rows = await repo.list_documents(limit=min(limit, 200), offset=max(offset, 0))
    return list(rows)


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(document_id: uuid.UUID, db: DbSessionDep) -> DocumentRow:
    repo = DocumentRepository(db)
    row = await repo.get(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return row


@router.get("/documents/{document_id}/file")
async def get_document_file(document_id: uuid.UUID, db: DbSessionDep, settings: SettingsDep) -> FileResponse:
    """Stream original bytes for local source preview (same host as API; path traversal guarded)."""
    repo = DocumentRepository(db)
    row = await repo.get(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    root = Path(settings.documents_base_path).resolve()
    abs_path = (root / row.storage_relpath).resolve()
    try:
        abs_path.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid storage path") from exc
    if not abs_path.is_file():
        raise HTTPException(status_code=404, detail="File not found on disk")
    media = row.mime_type or "application/octet-stream"
    return FileResponse(abs_path, media_type=media, filename=row.original_filename)


@router.get("/documents/{document_id}/chunks", response_model=list[DocumentChunkOut])
async def list_document_chunks(document_id: uuid.UUID, db: DbSessionDep) -> list[DocumentChunkRow]:
    repo = DocumentRepository(db)
    if await repo.get(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return list(await repo.list_chunks(document_id))


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_document(
    request: Request,
    document_id: uuid.UUID,
    db: DbSessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> Response:
    repo = DocumentRepository(db)
    row = await repo.get(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")

    qdrant = getattr(request.app.state, "qdrant_client", None)
    if qdrant is not None:
        delete_document_points(qdrant, document_id)

    root = Path(settings.documents_base_path).resolve()
    doc_dir = (root / str(document_id)).resolve()
    try:
        doc_dir.relative_to(root)
    except ValueError:
        pass
    else:
        if doc_dir.is_dir():
            shutil.rmtree(doc_dir, ignore_errors=True)

    await repo.delete(document_id)
    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="knowledge.document_delete",
        target_type="document",
        target_id=str(document_id),
        details={"filename": row.original_filename},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/documents/{document_id}/reindex", response_model=DocumentOut)
async def reindex_document(
    request: Request,
    background_tasks: BackgroundTasks,
    document_id: uuid.UUID,
    db: DbSessionDep,
    settings: SettingsDep,
    actor: ActorDep,
    _: SensitiveOperationDep,
) -> DocumentRow:
    repo = DocumentRepository(db)
    row = await repo.get(document_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    root = Path(settings.documents_base_path).resolve()
    abs_path = (root / row.storage_relpath).resolve()
    if not abs_path.is_file():
        raise HTTPException(status_code=400, detail="Original file not found on disk; cannot reindex.")

    await repo.set_status(document_id, "pending", error_message=None, chunk_count=0)
    await db.commit()

    factory = request.app.state.async_session_factory
    qdrant = getattr(request.app.state, "qdrant_client", None)
    background_tasks.add_task(run_ingestion_background, factory, settings, qdrant, document_id)

    audit = AuditRepository(db)
    await audit.append(
        actor=actor,
        action="knowledge.reindex",
        target_type="document",
        target_id=str(document_id),
        details={},
    )
    await db.commit()
    row = await repo.get(document_id)
    assert row is not None
    return row


@router.post("/search", response_model=SearchResponse)
async def search_knowledge(
    request: Request,
    body: SearchRequest,
    settings: SettingsDep,
) -> SearchResponse:
    client = _qdrant(request)
    embedder = build_embedder(settings)
    vec = (await embedder.embed_texts([body.query]))[0]
    hits = search_chunks(client, query_vector=vec, limit=body.limit)
    out: list[SearchHitOut] = []
    for h in hits:
        p = h.payload or {}
        out.append(
            SearchHitOut(
                score=float(h.score),
                document_id=str(p.get("document_id", "")),
                document_name=p.get("document_name"),
                chunk_index=p.get("chunk_index"),
                text=p.get("text"),
                snippet=p.get("snippet"),
                page_number=p.get("page_number"),
                section_title=p.get("section_title"),
                char_start=p.get("char_start"),
                char_end=p.get("char_end"),
                page_anchor=p.get("page_anchor"),
                bbox=p.get("bbox"),
                token_count=p.get("token_count"),
            )
        )
    return SearchResponse(hits=out)
