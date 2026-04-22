from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.main import create_app


@pytest.fixture()
def client_k(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "k.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("QDRANT_URL", "memory")
    monkeypatch.setenv("DOCUMENTS_BASE_PATH", str(tmp_path / "documents"))
    monkeypatch.setenv("KNOWLEDGE_MAX_UPLOAD_BYTES", str(1024 * 1024))
    clear_settings_cache()
    # Context manager runs ASGI lifespan so `async_session_factory` is bound before requests.
    with TestClient(create_app()) as client:
        yield client


def test_upload_rejects_bad_extension(client_k: TestClient) -> None:
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("evil.exe", b"x", "application/octet-stream")},
        headers={"X-Volta-Actor": "tester"},
    )
    assert r.status_code == 400
    assert "Unsupported" in r.json()["detail"]


def test_upload_rejects_oversize(client_k: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KNOWLEDGE_MAX_UPLOAD_BYTES", "64")
    clear_settings_cache()
    with TestClient(create_app()) as client2:
        r = client2.post(
            "/api/v1/knowledge/upload",
            files={"file": ("big.txt", b"x" * 200, "text/plain")},
            headers={"X-Volta-Actor": "tester"},
        )
    assert r.status_code == 413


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


def test_upload_ingest_txt_chunk_metadata_and_search(client_k: TestClient) -> None:
    long_body = ("Section A\n\n" + "word " * 800 + "\n\nSection B\n\n" + "tail " * 200).encode("utf-8")
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("notes.txt", long_body, "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    body = _wait_ready(client_k, doc_id)
    assert body["status"] == "ready", body.get("error_message")
    assert body["chunk_count"] >= 1

    cr = client_k.get(f"/api/v1/knowledge/documents/{doc_id}/chunks")
    assert cr.status_code == 200
    chunks = cr.json()
    assert len(chunks) == body["chunk_count"]
    c0 = chunks[0]
    assert "text" in c0 and c0["snippet"]
    assert c0["chunk_index"] == 0
    assert c0["token_count"] is not None
    assert c0["char_start"] is not None
    assert c0["char_end"] is not None

    sr = client_k.post("/api/v1/knowledge/search", json={"query": "Section A word", "limit": 5})
    assert sr.status_code == 200
    hits = sr.json()["hits"]
    assert len(hits) >= 1
    assert hits[0]["document_id"] == doc_id


def test_delete_removes_document_chunks_and_vectors(client_k: TestClient) -> None:
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("z.txt", b"unique-xyz-123\n\nsecond block", "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    doc_id = r.json()["id"]
    body = _wait_ready(client_k, doc_id)
    assert body["status"] == "ready"

    d = client_k.delete(f"/api/v1/knowledge/documents/{doc_id}", headers={"X-Volta-Actor": "tester"})
    assert d.status_code == 204

    assert client_k.get(f"/api/v1/knowledge/documents/{doc_id}").status_code == 404

    sr = client_k.post("/api/v1/knowledge/search", json={"query": "unique-xyz-123", "limit": 3})
    assert sr.status_code == 200
    assert all(h["document_id"] != doc_id for h in sr.json()["hits"])


def test_reindex_recreates_chunks(client_k: TestClient) -> None:
    r = client_k.post(
        "/api/v1/knowledge/upload",
        files={"file": ("r.txt", b"alpha beta gamma", "text/plain")},
        headers={"X-Volta-Actor": "tester"},
    )
    doc_id = r.json()["id"]
    assert _wait_ready(client_k, doc_id)["status"] == "ready"
    n0 = len(client_k.get(f"/api/v1/knowledge/documents/{doc_id}/chunks").json())
    assert n0 >= 1

    rr = client_k.post(
        f"/api/v1/knowledge/documents/{doc_id}/reindex",
        headers={"X-Volta-Actor": "tester"},
    )
    assert rr.status_code == 200
    assert rr.json()["status"] == "pending"
    assert _wait_ready(client_k, doc_id)["status"] == "ready"
    n1 = len(client_k.get(f"/api/v1/knowledge/documents/{doc_id}/chunks").json())
    assert n1 >= 1


def test_list_documents(client_k: TestClient) -> None:
    r = client_k.get("/api/v1/knowledge/documents")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_search_requires_qdrant(client_k: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    db_file = tmp_path / "n.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.delenv("QDRANT_URL", raising=False)
    clear_settings_cache()
    with TestClient(create_app()) as c:
        r = c.post("/api/v1/knowledge/search", json={"query": "x"})
    assert r.status_code == 503
