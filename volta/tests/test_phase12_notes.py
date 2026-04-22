from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.main import create_app


@pytest.fixture()
def client_db(tmp_path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "p12.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "exports"))
    monkeypatch.setenv("QDRANT_URL", "memory")
    clear_settings_cache()
    with TestClient(create_app()) as client:
        yield client


def _session(client: TestClient) -> str:
    r = client.post("/api/v1/sessions", json={"title": "n12"})
    assert r.status_code == 201
    return r.json()["id"]


def test_notes_crud_pin_search(client_db: TestClient) -> None:
    sid = _session(client_db)
    r = client_db.post(
        f"/api/v1/sessions/{sid}/notes",
        json={"note_type": "finding", "title": "Alpha finding", "content": "unique-xyz-note-body", "is_pinned": False},
        headers={"X-Volta-Actor": "t"},
    )
    assert r.status_code == 201
    nid = r.json()["id"]
    assert client_db.post(f"/api/v1/notes/{nid}/pin", headers={"X-Volta-Actor": "t"}).status_code == 200
    lst = client_db.get(f"/api/v1/sessions/{sid}/notes?pinned_only=true")
    assert lst.status_code == 200
    assert len(lst.json()) == 1
    sr = client_db.get(f"/api/v1/sessions/{sid}/notes?q=unique-xyz")
    assert sr.status_code == 200
    assert len(sr.json()) >= 1


def test_save_to_notes_preserves_citations_and_reopen(client_db: TestClient) -> None:
    sid = _session(client_db)
    rs = client_db.post(
        "/api/v1/rules",
        json={
            "name": "N12",
            "rules": [{"pattern": "badword", "severity": "warn", "priority": 1, "explanation": "hit"}],
        },
        headers={"X-Volta-Actor": "t"},
    )
    rid = rs.json()["id"]
    assert client_db.post(
        f"/api/v1/sessions/{sid}/rules/activate",
        json={"rule_set_id": rid},
        headers={"X-Volta-Actor": "t"},
    ).status_code == 200

    vr = client_db.post(
        "/api/v1/review/verify",
        json={"session_id": sid, "text": "contains badword here", "mode": "selection", "include_knowledge": False},
        headers={"X-Volta-Actor": "t"},
    )
    assert vr.status_code == 200
    cids = vr.json().get("correction_ids") or []
    assert len(cids) == 1
    cid = cids[0]

    # enrich payload with synthetic citation for reopen hints
    from sqlalchemy import update
    from app.db.engine import create_async_engine_from_settings, create_session_factory
    from app.config import get_settings
    from app.db.models import CorrectionRow
    import asyncio

    settings = get_settings()
    eng = create_async_engine_from_settings(settings)
    assert eng is not None
    factory = create_session_factory(eng)

    cites = [{"document_id": str(uuid.uuid4()), "chunk_index": 0, "snippet": "snip"}]

    async def _patch_payload() -> None:
        async with factory() as session:
            await session.execute(
                update(CorrectionRow)
                .where(CorrectionRow.id == uuid.UUID(cid))
                .values(payload={"citations": cites, "origin_badge": "Rules"})
            )
            await session.commit()
        await eng.dispose()

    asyncio.run(_patch_payload())

    sn = client_db.post(
        f"/api/v1/review/corrections/{cid}/save_to_notes",
        json={},
        headers={"X-Volta-Actor": "t"},
    )
    assert sn.status_code == 200, sn.text
    note_id = sn.json()["note_id"]

    gr = client_db.get(f"/api/v1/notes/{note_id}")
    assert gr.status_code == 200
    body = gr.json()
    assert body["note"]["linked_correction_id"] == cid
    assert body["linked_correction"] is not None
    assert isinstance(body["linked_correction"]["payload"], dict)
    assert body["note"]["linked_citations"] == cites
    hints = body["evidence_reopen"]
    assert len(hints) >= 1
    assert "/api/v1/source-preview/" in hints[0]["preview_url"]


def test_correction_dismiss_and_double_save_conflict(client_db: TestClient) -> None:
    sid = _session(client_db)
    rs = client_db.post(
        "/api/v1/rules",
        json={"name": "D12", "rules": [{"pattern": "x12", "severity": "warn", "priority": 0, "explanation": "e"}]},
        headers={"X-Volta-Actor": "t"},
    )
    rid = rs.json()["id"]
    client_db.post(f"/api/v1/sessions/{sid}/rules/activate", json={"rule_set_id": rid}, headers={"X-Volta-Actor": "t"})
    vr = client_db.post(
        "/api/v1/review/verify",
        json={"session_id": sid, "text": "x12", "mode": "selection"},
        headers={"X-Volta-Actor": "t"},
    )
    cid = vr.json()["correction_ids"][0]
    assert client_db.post(f"/api/v1/review/corrections/{cid}/dismiss", headers={"X-Volta-Actor": "t"}).status_code == 200
    assert (
        client_db.post(f"/api/v1/review/corrections/{cid}/save_to_notes", headers={"X-Volta-Actor": "t"}).status_code
        == 200
    )
    assert client_db.post(f"/api/v1/review/corrections/{cid}/save_to_notes", headers={"X-Volta-Actor": "t"}).status_code == 409


def test_manual_verify_rules_only_no_knowledge(client_db: TestClient) -> None:
    sid = _session(client_db)
    r = client_db.post(
        "/api/v1/review/manual-verify",
        json={
            "session_id": sid,
            "text": "plain text no rules",
            "mode": "selection",
            "include_rules": True,
            "include_knowledge": False,
            "source": "conversation_history",
        },
        headers={"X-Volta-Actor": "t"},
    )
    assert r.status_code == 200
    assert r.json().get("manual_verify", {}).get("display_only") is True
    assert r.json().get("manual_verify", {}).get("check_knowledge") is False
