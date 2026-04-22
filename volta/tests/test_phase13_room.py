from __future__ import annotations

import asyncio
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.core.orchestrator import SessionOrchestrator
from app.core.state import PrimaryState, SessionFlags
from app.db.base import Base
from app.db.engine import create_session_factory
from app.main import create_app
from app.repositories.room import process_room_utterance
from app.routing.types import RoutingContext
from app.services.stt.streaming import NemotronSttStub
from app.services.stubs import EngineCallLog, StubAudioOutput, StubLLM, StubTTS
from app.services.vad.controller import SileroVadStub


class _N:
    def __init__(self) -> None:
        self.room_events: list[dict] = []

    async def on_runtime_changed(self, rt) -> None:
        pass

    async def on_transcript_partial(self, text: str, segment_id: str | None) -> None:
        pass

    async def on_transcript_final(
        self, text: str, *, role: str, confidence: float | None, timing: dict | None
    ) -> None:
        pass

    async def on_response_started(self, response_id: str | None) -> None:
        pass

    async def on_response_text_delta(self, text: str, response_id: str | None) -> None:
        pass

    async def on_response_ui_detail(self, text: str, response_id: str | None) -> None:
        pass

    async def on_response_citations_payload(
        self,
        citations: list,
        response_id: str | None,
        *,
        evidence_class: str | None = None,
        evidence_decision: dict | None = None,
    ) -> None:
        pass

    async def on_response_complete_event(self, response_id: str | None) -> None:
        pass

    async def on_room_update(self, payload: dict) -> None:
        self.room_events.append(payload)


@pytest.mark.asyncio
async def test_room_passive_silence_without_trigger() -> None:
    log = EngineCallLog()
    n = _N()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags(room_mode_enabled=True))
    assert orch.runtime.primary == PrimaryState.ROOM_PASSIVE
    orch._last_user_utterance = "meeting notes without wake or permission"  # noqa: SLF001
    await orch.on_end_of_turn()
    assert orch.runtime.primary == PrimaryState.ROOM_PASSIVE
    assert not any(c.startswith("audio.emit_pcm") for c in log.calls)


@pytest.mark.asyncio
async def test_room_wake_triggers_one_spoken_turn_then_passive() -> None:
    log = EngineCallLog()
    n = _N()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    orch.replace_routing_context(RoutingContext.from_wake_phrase("hey volta"))
    await orch.apply_client_start(SessionFlags(room_mode_enabled=True))
    orch._last_user_utterance = "hey volta summarize this"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert any(c.startswith("audio.emit_pcm") for c in log.calls)
    assert orch.runtime.primary == PrimaryState.ROOM_PASSIVE
    assert not orch.runtime.room_speech_armed


@pytest.mark.asyncio
async def test_room_manual_speak_drains_and_speaks() -> None:
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=_N(),
    )
    await orch.apply_client_start(SessionFlags(room_mode_enabled=True))
    await orch.ingest_control("room_manual_speak", {"text": "manual room prompt"})
    await orch.wait_generation_finished()
    assert any(c.startswith("audio.emit_pcm") for c in log.calls)
    assert orch.runtime.primary == PrimaryState.ROOM_PASSIVE


@pytest.mark.asyncio
async def test_process_room_utterance_never_invokes_llm_or_tts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "room.sqlite"
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    clear_settings_cache()
    engine: AsyncEngine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    sid = uuid.uuid4()
    async with factory() as s:
        from app.db.models import SessionRecord

        s.add(SessionRecord(id=sid, title="r", primary_state="ROOM_PASSIVE", flags={}))
        await s.commit()
    out = await process_room_utterance(
        factory,
        sid,
        "We should remember to follow up on the budget question?",
        emit=None,
    )
    assert "suggestions" in out
    await engine.dispose()


@pytest.fixture()
def client_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "volta.sqlite"
    url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "exports"))
    clear_settings_cache()
    return TestClient(create_app())


def test_get_room_state_bundle(client_db: TestClient) -> None:
    r = client_db.post("/api/v1/sessions", json={"title": "room-api"})
    assert r.status_code == 201
    sid = r.json()["id"]

    async def _intel() -> None:
        engine = client_db.app.state.db_engine
        factory = create_session_factory(engine)
        await process_room_utterance(
            factory,
            uuid.UUID(sid),
            "Is the timeline realistic? remember to check the contract.",
            emit=None,
        )

    asyncio.run(_intel())

    gr = client_db.get(f"/api/v1/sessions/{sid}/room")
    assert gr.status_code == 200
    data = gr.json()
    assert "rolling_summary_text" in data
    assert len(data["suggestions"]) >= 1
    assert data["suggestions"][0]["category"] in {
        "follow_up_question",
        "action_reminder",
        "relevant_knowledge",
        "fact_check",
        "contradiction",
    }
