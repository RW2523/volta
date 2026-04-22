from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.deps import DbSessionDep, SettingsDep
from app.repositories.documents import DocumentRepository
from app.services.preview.payload import build_source_preview_payload

router = APIRouter(prefix="/source-preview")


class CitationRef(BaseModel):
    model_config = ConfigDict(extra="ignore")

    document_id: uuid.UUID
    chunk_index: int = Field(ge=0)


class SourcePreviewResolveRequest(BaseModel):
    citations: list[CitationRef] = Field(default_factory=list, max_length=32)


class SourcePreviewResolveItem(BaseModel):
    ok: bool
    document_id: str | None = None
    chunk_index: int | None = None
    preview: dict[str, Any] | None = None
    error: str | None = None


class SourcePreviewResolveResponse(BaseModel):
    previews: list[SourcePreviewResolveItem]


@router.get("/{document_id}/{chunk_index}")
async def get_source_preview(
    document_id: uuid.UUID,
    chunk_index: int,
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    if chunk_index < 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid chunk_index")
    repo = DocumentRepository(db)
    doc = await repo.get(document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    chunk = await repo.get_chunk_by_index(document_id, chunk_index)
    if chunk is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chunk not found")
    return build_source_preview_payload(document=doc, chunk=chunk, settings=settings)


@router.post("/resolve", response_model=SourcePreviewResolveResponse)
async def resolve_source_previews(
    body: SourcePreviewResolveRequest,
    db: DbSessionDep,
    settings: SettingsDep,
) -> SourcePreviewResolveResponse:
    repo = DocumentRepository(db)
    out: list[SourcePreviewResolveItem] = []
    for ref in body.citations:
        doc = await repo.get(ref.document_id)
        if doc is None:
            out.append(
                SourcePreviewResolveItem(
                    ok=False,
                    document_id=str(ref.document_id),
                    chunk_index=ref.chunk_index,
                    error="document_not_found",
                )
            )
            continue
        chunk = await repo.get_chunk_by_index(ref.document_id, ref.chunk_index)
        if chunk is None:
            out.append(
                SourcePreviewResolveItem(
                    ok=False,
                    document_id=str(ref.document_id),
                    chunk_index=ref.chunk_index,
                    error="chunk_not_found",
                )
            )
            continue
        out.append(
            SourcePreviewResolveItem(
                ok=True,
                document_id=str(ref.document_id),
                chunk_index=ref.chunk_index,
                preview=build_source_preview_payload(document=doc, chunk=chunk, settings=settings),
            )
        )
    return SourcePreviewResolveResponse(previews=out)
