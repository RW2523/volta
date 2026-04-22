from __future__ import annotations

import asyncio
import json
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
from app.db.models import AuditLogRow
from app.main import create_app
from app.repositories.sessions import SessionRepository
from app.repositories.transcripts import TranscriptRepository


@pytest.fixture()
def client_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "volta.sqlite"
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "exports"))
    clear_settings_cache()
    return TestClient(create_app())


async def _audit_row_count(engine: AsyncEngine) -> int:
    factory = create_session_factory(engine)
    async with factory() as session:
        return int((await session.execute(select(func.count()).select_from(AuditLogRow))).scalar_one())


def test_sessions_api_crud_export_delete_audit(client_db: TestClient) -> None:
    r = client_db.post("/api/v1/sessions", json={"title": "room-1"})
    assert r.status_code == 201
    body = r.json()
    sid = body["id"]
    assert uuid.UUID(sid)
    assert body["title"] == "room-1"

    r = client_db.get("/api/v1/sessions")
    assert r.status_code == 200
    assert any(s["id"] == sid for s in r.json())

    r = client_db.patch(
        f"/api/v1/sessions/{sid}",
        json={"primary_state": "LISTENING", "flags": {"room_mode_enabled": True}},
    )
    assert r.status_code == 200
    assert r.json()["primary_state"] == "LISTENING"
    assert r.json()["flags"]["room_mode_enabled"] is True

    exp = client_db.post(f"/api/v1/sessions/{sid}/export", headers={"X-Volta-Actor": "tester"})
    assert exp.status_code == 200
    data = exp.json()
    assert data["bytes_written"] > 0
    export_path = Path(data["path"])
    assert export_path.is_file()
    loaded = json.loads(export_path.read_text(encoding="utf-8"))
    assert loaded["session"]["id"] == sid

    r = client_db.delete(f"/api/v1/sessions/{sid}", headers={"X-Volta-Actor": "tester"})
    assert r.status_code == 204
    r = client_db.get(f"/api/v1/sessions/{sid}")
    assert r.status_code == 404

    engine: AsyncEngine = client_db.app.state.db_engine
    n_audit = asyncio.run(_audit_row_count(engine))
    assert n_audit >= 2


@pytest.mark.asyncio
async def test_transcript_segments_distinct_from_turns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "t.sqlite"
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    clear_settings_cache()
    from app.config import get_settings

    settings = get_settings()
    engine = create_async_engine(settings.database_url or url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    async with factory() as session:
        srepo = SessionRepository(session)
        sess = await srepo.create(title="x")
        sid = sess.id
        trepo = TranscriptRepository(session)
        await trepo.append_segment(sid, speaker_role="user", text="par", is_final=False, confidence=0.2)
        await trepo.append_segment(
            sid,
            speaker_role="user",
            text="partial merged text",
            is_final=True,
            confidence=0.95,
            timestamp_start=1.0,
            timestamp_end=2.0,
        )
        await trepo.append_merged_turn(
            sid,
            role="user",
            content="partial merged text",
            route="casual_chat",
            confidence=0.95,
        )
        await trepo.append_merged_turn(
            sid,
            role="assistant",
            content="reply",
            route="casual_chat",
            confidence=None,
        )
        await trepo.mark_latest_open_turn_interrupted(sid)
        await session.commit()

    async with factory() as session:
        trepo = TranscriptRepository(session)
        segs, turns = await trepo.fetch_transcript(sid, search=None)
        assert len(segs) == 2
        assert len(turns) == 2
        assert turns[-1].role == "assistant"
        assert turns[-1].was_interrupted is True

        segs2, turns2 = await trepo.fetch_transcript(sid, search="merged")
        assert len(segs2) >= 1
        assert len(turns2) >= 1

    await engine.dispose()


@pytest.mark.asyncio
async def test_db_transcript_hooks_stt_final_writes_segment_and_turn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "hooks.sqlite"
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    clear_settings_cache()
    from app.config import get_settings
    from app.services.stt.streaming import SttFinal, SttPartial
    from app.services.transcript_persistence import DbTranscriptHooks

    settings = get_settings()
    engine = create_async_engine(settings.database_url or url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    async with factory() as session:
        srepo = SessionRepository(session)
        sess = await srepo.create()
        sid = sess.id
        await session.commit()

    hooks = DbTranscriptHooks(factory, sid)
    await hooks.on_stt_partial(SttPartial(text="h", confidence=0.1))
    await hooks.on_stt_final_user(SttFinal(text="hello", confidence=0.9, timing={"start": 0.0, "end": 1.0}))

    async with factory() as session:
        trepo = TranscriptRepository(session)
        segs, turns = await trepo.fetch_transcript(sid, search=None)
        assert len(segs) == 2
        assert segs[-1].is_final is True
        assert len(turns) == 1
        assert turns[0].content == "hello"

    await engine.dispose()
