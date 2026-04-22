"""Upload validation for Knowledge Mode (`architecture.md` §7.6, §11)."""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException, status

# MVP supported types (case-insensitive extension).
_ALLOWED_EXT = frozenset({".pdf", ".docx", ".txt", ".md", ".markdown", ".pptx"})


def normalized_extension(filename: str) -> str:
    suf = Path(filename).suffix.lower()
    if suf == ".markdown":
        return ".md"
    return suf


def assert_allowed_file(filename: str) -> str:
    ext = normalized_extension(filename)
    if ext not in _ALLOWED_EXT and ext != ".md":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file type ({ext or 'none'}). "
                f"Allowed: PDF, DOCX, TXT, Markdown, PPTX."
            ),
        )
    return ext


def assert_upload_size(size: int, max_bytes: int) -> None:
    if size <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty upload.",
        )
    if size > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {max_bytes} bytes.",
        )
