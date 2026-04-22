from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DocumentChunkRow, DocumentRow


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        document_id: uuid.UUID,
        original_filename: str,
        storage_relpath: str,
        mime_type: str | None,
        size_bytes: int,
    ) -> DocumentRow:
        row = DocumentRow(
            id=document_id,
            original_filename=original_filename,
            storage_relpath=storage_relpath,
            mime_type=mime_type,
            size_bytes=size_bytes,
            status="pending",
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def get(self, document_id: uuid.UUID) -> DocumentRow | None:
        return await self._session.get(DocumentRow, document_id)

    async def list_documents(self, *, limit: int = 50, offset: int = 0) -> Sequence[DocumentRow]:
        q = (
            select(DocumentRow).order_by(DocumentRow.created_at.desc()).offset(offset).limit(limit)
        )
        return (await self._session.execute(q)).scalars().all()

    async def delete(self, document_id: uuid.UUID) -> bool:
        row = await self.get(document_id)
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True

    async def set_status(
        self,
        document_id: uuid.UUID,
        status: str,
        *,
        error_message: str | None = None,
        chunk_count: int | None = None,
    ) -> None:
        row = await self.get(document_id)
        if row is None:
            return
        row.status = status
        row.error_message = error_message
        if chunk_count is not None:
            row.chunk_count = chunk_count
        await self._session.flush()

    async def delete_all_chunks(self, document_id: uuid.UUID) -> None:
        await self._session.execute(delete(DocumentChunkRow).where(DocumentChunkRow.document_id == document_id))
        await self._session.flush()

    async def insert_chunks(self, rows: list[DocumentChunkRow]) -> None:
        self._session.add_all(rows)
        await self._session.flush()

    async def list_chunks(self, document_id: uuid.UUID) -> Sequence[DocumentChunkRow]:
        q = (
            select(DocumentChunkRow)
            .where(DocumentChunkRow.document_id == document_id)
            .order_by(DocumentChunkRow.chunk_index.asc())
        )
        return (await self._session.execute(q)).scalars().all()

    async def get_chunk_by_index(self, document_id: uuid.UUID, chunk_index: int) -> DocumentChunkRow | None:
        q = select(DocumentChunkRow).where(
            DocumentChunkRow.document_id == document_id,
            DocumentChunkRow.chunk_index == chunk_index,
        )
        return (await self._session.execute(q)).scalar_one_or_none()

    async def count_chunks(self, document_id: uuid.UUID) -> int:
        q = select(func.count()).select_from(DocumentChunkRow).where(DocumentChunkRow.document_id == document_id)
        return int((await self._session.execute(q)).scalar_one())
