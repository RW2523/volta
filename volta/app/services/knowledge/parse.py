"""Document parsing: Docling when installed, structured fallbacks otherwise."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ParsedBlock:
    text: str
    page_number: int | None = None
    section_title: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    page_anchor: str | None = None
    bbox: dict | list | None = None


def _parse_plain(path: Path) -> list[ParsedBlock]:
    text = path.read_text(encoding="utf-8", errors="replace")
    n = len(text)
    return [ParsedBlock(text=text, page_number=1, char_start=0, char_end=n, page_anchor="p1")]


def _parse_pdf_pypdf(path: Path) -> list[ParsedBlock]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    blocks: list[ParsedBlock] = []
    offset = 0
    for i, page in enumerate(reader.pages, start=1):
        t = page.extract_text() or ""
        if t.strip():
            blocks.append(
                ParsedBlock(
                    text=t,
                    page_number=i,
                    char_start=offset,
                    char_end=offset + len(t),
                    page_anchor=f"p{i}",
                )
            )
            offset += len(t) + 2
    return blocks if blocks else [ParsedBlock(text="", page_number=1)]


def _parse_docx(path: Path) -> list[ParsedBlock]:
    import docx  # type: ignore[import-untyped]

    d = docx.Document(str(path))
    parts: list[str] = []
    for p in d.paragraphs:
        if p.text.strip():
            parts.append(p.text)
    text = "\n\n".join(parts)
    n = len(text)
    title = d.core_properties.title
    return [ParsedBlock(text=text, page_number=1, section_title=title, char_start=0, char_end=n)]


def _parse_pptx(path: Path) -> list[ParsedBlock]:
    from pptx import Presentation  # type: ignore[import-untyped]

    prs = Presentation(str(path))
    blocks: list[ParsedBlock] = []
    offset = 0
    for si, slide in enumerate(prs.slides, start=1):
        texts: list[str] = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text:
                texts.append(shape.text)
        t = "\n".join(texts)
        if t.strip():
            blocks.append(
                ParsedBlock(
                    text=t,
                    page_number=si,
                    section_title=f"Slide {si}",
                    char_start=offset,
                    char_end=offset + len(t),
                    page_anchor=f"slide-{si}",
                )
            )
            offset += len(t) + 2
    return blocks if blocks else [ParsedBlock(text="", page_number=1)]


def _parse_docling(path: Path) -> list[ParsedBlock]:
    from docling.document_converter import DocumentConverter

    conv = DocumentConverter()
    res = conv.convert(str(path))
    md = res.document.export_to_markdown()
    n = len(md)
    return [ParsedBlock(text=md, page_number=1, char_start=0, char_end=n, page_anchor="docling-md")]


def parse_document(path: Path, ext: str) -> list[ParsedBlock]:
    """
    Prefer Docling for structured office/PDF when available; fall back to lightweight extractors.
    """
    ext = ext.lower()
    if ext in (".txt", ".md"):
        return _parse_plain(path)

    if ext in (".pdf", ".docx", ".pptx"):
        try:
            blocks = _parse_docling(path)
            if any(b.text.strip() for b in blocks):
                logger.info("parsed with docling path=%s", path)
                return blocks
        except Exception as e:
            logger.warning("docling parse failed path=%s err=%s; using fallback", path, e)

    if ext == ".pdf":
        return _parse_pdf_pypdf(path)
    if ext == ".docx":
        return _parse_docx(path)
    if ext == ".pptx":
        return _parse_pptx(path)

    return _parse_plain(path)
