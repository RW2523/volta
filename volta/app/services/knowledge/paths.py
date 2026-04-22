"""Safe paths under the documents root (`architecture.md` §11.3)."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import HTTPException, status


def sanitize_filename(original: str, max_len: int = 180) -> str:
    """Strip directories and keep only a conservative filename alphabet."""
    name = Path(original).name
    if not name or name in (".", ".."):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid filename.")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    name = name.strip("._") or "document"
    return name[:max_len]


def document_dir_for_id(doc_id: uuid.UUID) -> str:
    """Relative directory: `{uuid}` — no user-controlled segments."""
    return str(doc_id)


def build_storage_relpath(doc_id: uuid.UUID, safe_name: str) -> str:
    return f"{document_dir_for_id(doc_id)}/{safe_name}"
