from __future__ import annotations

import time
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.db.models import DocumentChunkRow
from app.main import create_app
from app.services.preview.payload import build_fallback_highlight


@pytest.fixture()
def client_k(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "k.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("QDRANT_URL", "memory")
    monkeypatch.setenv("DOCUMENTS_BASE_PATH", str(tmp_path / "documents"))
    monkeypatch.setenv("KNOWLEDGE_MAX_UPLOAD_BYTES", str(1024 * 1024))
    clear_settings_cache()
    with TestClient(create_app()) as client:
        yield client


def _wait_ready(client: TestClient, doc_id: str, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = client.get(f"/api/v1/knowledge/documents/{doc_id}")
        assert r.status_code == 200
        body = r.json()
        if body["status"] in ("ready", "error"):
            return body
        time.sleep(0.05)
    raise AssertionError("ingestion did not complete")


def test_get_source_preview_after_upload(client_k: TestClient) -> None:
    body = b"Intro line\n\n" + (b"word " * 200) + b"\n\nSection Two\n\ntail"
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("p10.txt", body, "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    st = _wait_ready(client_k, doc_id)
    assert st["status"] == "ready"

    pr = client_k.get(f"/api/v1/source-preview/{doc_id}/0")
    assert pr.status_code == 200, pr.text
    p = pr.json()
    assert p["document_id"] == doc_id
    assert p["document_name"] == "p10.txt"
    assert p["chunk_index"] == 0
    assert "snippet" in p and "chunk_text" in p
    assert p["file_view_url"] == f"/api/v1/knowledge/documents/{doc_id}/file"
    fh = p["fallback_highlight"]
    assert fh["mode"] in ("bbox", "approximate_text", "snippet_only")


def test_get_source_preview_chunk_404(client_k: TestClient) -> None:
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("tiny.txt", b"one line only", "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    assert r.status_code == 201
    doc_id = r.json()["id"]
    st = _wait_ready(client_k, doc_id)
    assert st["status"] == "ready"
    bad = client_k.get(f"/api/v1/source-preview/{doc_id}/9999")
    assert bad.status_code == 404


def test_post_resolve_mixed(client_k: TestClient) -> None:
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("r.txt", b"alpha beta gamma delta", "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    assert r.status_code == 201
    doc_id = r.json()["id"]
    assert _wait_ready(client_k, doc_id)["status"] == "ready"

    missing = uuid.uuid4()
    rr = client_k.post(
        "/api/v1/source-preview/resolve",
        json={
            "citations": [
                {"document_id": doc_id, "chunk_index": 0},
                {"document_id": str(missing), "chunk_index": 0},
            ]
        },
    )
    assert rr.status_code == 200
    items = rr.json()["previews"]
    assert len(items) == 2
    assert items[0]["ok"] is True
    assert items[0]["preview"]["document_id"] == doc_id
    assert items[1]["ok"] is False
    assert items[1]["error"] == "document_not_found"


def test_build_fallback_highlight_bbox_mode() -> None:
    c = DocumentChunkRow(
        id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        chunk_index=0,
        text="body",
        page_number=2,
        section_title="S",
        char_start=0,
        char_end=2,
        snippet="bo",
        page_anchor=None,
        bbox={"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.05},
        token_count=2,
        qdrant_point_id=None,
    )
    fh = build_fallback_highlight(c)
    assert fh["mode"] == "bbox"
    assert fh["bbox"] == c.bbox


def test_build_fallback_highlight_snippet_only_when_no_page_or_bbox() -> None:
    c = DocumentChunkRow(
        id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        chunk_index=0,
        text="only text here",
        page_number=None,
        section_title=None,
        char_start=None,
        char_end=None,
        snippet="text",
        page_anchor=None,
        bbox=None,
        token_count=None,
        qdrant_point_id=None,
    )
    fh = build_fallback_highlight(c)
    assert fh["mode"] == "snippet_only"
    assert "search_snippet" in fh


def test_knowledge_document_file_streams(client_k: TestClient) -> None:
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("stream.txt", b"hello-file", "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    assert r.status_code == 201
    doc_id = r.json()["id"]
    assert _wait_ready(client_k, doc_id)["status"] == "ready"
    fr = client_k.get(f"/api/v1/knowledge/documents/{doc_id}/file")
    assert fr.status_code == 200
    assert fr.content == b"hello-file"
