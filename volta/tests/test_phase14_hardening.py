from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.db.base import Base
from app.db.engine import create_session_factory
from app.db.models import AuditLogRow, SessionRecord, TranscriptTurnRow
from app.main import create_app
from app.repositories.transcripts import TranscriptRepository


@pytest.fixture()
def client_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "p14.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "exports"))
    monkeypatch.setenv("DOCUMENTS_BASE_PATH", str(tmp_path / "documents"))
    monkeypatch.setenv("QDRANT_URL", "memory")
    monkeypatch.setenv("KNOWLEDGE_MAX_UPLOAD_BYTES", str(1024 * 1024))
    clear_settings_cache()
    with TestClient(create_app()) as client:
        yield client


def test_export_forbidden_without_named_actor(client_db: TestClient) -> None:
    r = client_db.post("/api/v1/sessions", json={"title": "e14"})
    assert r.status_code == 201
    sid = r.json()["id"]
    bad = client_db.post(f"/api/v1/sessions/{sid}/export")
    assert bad.status_code == 403
    ok = client_db.post(f"/api/v1/sessions/{sid}/export", headers={"X-Volta-Actor": "auditor"})
    assert ok.status_code == 200


def test_export_requires_api_token_when_configured(client_db: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOLTA_API_TOKEN", "super-secret")
    clear_settings_cache()
    with TestClient(create_app()) as client:
        r = client.post("/api/v1/sessions", json={"title": "tok"})
        assert r.status_code == 201
        sid = r.json()["id"]
        assert client.post(f"/api/v1/sessions/{sid}/export", headers={"X-Volta-Actor": "u"}).status_code == 401
        assert (
            client.post(
                f"/api/v1/sessions/{sid}/export",
                headers={"X-Volta-Token": "super-secret"},
            ).status_code
            == 200
        )


def test_config_patch_requires_actor_when_db_configured(client_db: TestClient) -> None:
    bad = client_db.patch("/api/v1/config", json={"wake_phrase": "hey"})
    assert bad.status_code == 403
    ok = client_db.patch(
        "/api/v1/config",
        json={"wake_phrase": "hey there"},
        headers={"X-Volta-Actor": "admin"},
    )
    assert ok.status_code == 200
    assert ok.json()["body"]["wake_phrase"] == "hey there"


async def _audit_actions_count(engine: AsyncEngine, action: str) -> int:
    factory = create_session_factory(engine)
    async with factory() as session:
        q = select(func.count()).select_from(AuditLogRow).where(AuditLogRow.action == action)
        return int((await session.execute(q)).scalar_one())


def test_audit_row_on_export(client_db: TestClient) -> None:
    r = client_db.post("/api/v1/sessions", json={"title": "audit14"})
    sid = r.json()["id"]
    client_db.post(f"/api/v1/sessions/{sid}/export", headers={"X-Volta-Actor": "aud"})
    engine = client_db.app.state.db_engine
    n = asyncio.run(_audit_actions_count(engine, "session.export"))
    assert n >= 1


def test_health_includes_startup_order(client_db: TestClient) -> None:
    h = client_db.get("/api/v1/health")
    assert h.status_code == 200
    body = h.json()
    assert "startup_order" in body
    assert "postgresql" in body["startup_order"]


def test_rules_upload_rejects_non_json_filename(client_db: TestClient) -> None:
    r = client_db.post(
        "/api/v1/rules/upload",
        files={"file": ("rules.xml", b"{}", "application/json")},
        headers={"X-Volta-Actor": "t"},
    )
    assert r.status_code == 400
    assert ".json" in r.json()["detail"].lower()


def test_rate_limit_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "rl.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("DOCUMENTS_BASE_PATH", str(tmp_path / "documents"))
    monkeypatch.setenv("QDRANT_URL", "memory")
    monkeypatch.setenv("RATE_LIMIT_UPLOADS_PER_MINUTE", "2")
    clear_settings_cache()
    with TestClient(create_app()) as client:
        hdrs = {"X-Volta-Actor": "t"}
        for i in range(2):
            r = client.post(
                "/api/v1/knowledge/upload",
                files={"file": (f"a{i}.txt", b"hello", "text/plain")},
                headers=hdrs,
            )
            assert r.status_code == 201, r.text
        r3 = client.post(
            "/api/v1/knowledge/upload",
            files={"file": ("a2.txt", b"hello", "text/plain")},
            headers=hdrs,
        )
        assert r3.status_code == 429


def test_latency_persisted_endpoint(client_db: TestClient) -> None:
    r = client_db.post("/api/v1/sessions", json={"title": "lat"})
    sid = r.json()["id"]
    client_db.post(
        "/api/v1/review/check",
        json={"session_id": sid, "text": "hello world", "mode": "selection"},
    )
    lr = client_db.get(f"/api/v1/metrics/latency/persisted?session_id={sid}")
    assert lr.status_code == 200
    rows = lr.json()
    assert isinstance(rows, list)
    assert any(x.get("stage") == "review_generation" for x in rows)


@pytest.mark.asyncio
async def test_interrupted_turn_marking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "intr.sqlite"
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "ex2"))
    clear_settings_cache()
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    sid = uuid.uuid4()
    async with factory() as session:
        session.add(SessionRecord(id=sid, title="intr", primary_state="LISTENING", flags={}))
        session.add(
            TranscriptTurnRow(
                session_id=sid,
                turn_index=1,
                role="user",
                content="partial",
                route=None,
                was_interrupted=False,
            )
        )
        await session.commit()
    async with factory() as session:
        n = await TranscriptRepository(session).mark_latest_open_turn_interrupted(sid)
        await session.commit()
    assert n == 1
    async with factory() as session:
        q = select(TranscriptTurnRow).where(TranscriptTurnRow.session_id == sid)
        rows = list((await session.execute(q)).scalars().all())
    assert rows and rows[0].was_interrupted is True
    await engine.dispose()
