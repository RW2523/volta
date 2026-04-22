"""
Phase 15 release-gating scenarios (`requirements.md`, `architecture.md` MVP closure).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.db.models  # noqa: F401
from app.config import clear_settings_cache
from app.main import create_app

from app.core.orchestrator import SessionOrchestrator
from app.core.state import PrimaryState, SessionFlags
from app.services.stt.streaming import NemotronSttStub
from app.services.stubs import EngineCallLog, StubAudioOutput, StubLLM, StubTTS
from app.services.tts.tiered_tts import TieredTtsEngine
from app.services.vad.controller import SileroVadStub


class _Notifier:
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
        pass


class _PrimaryFailBeforeAudio:
    """TTS port that errors before yielding PCM (fallback should run for whole utterance)."""

    async def stop(self) -> None:
        pass

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        del text
        raise RuntimeError("primary unavailable before audio")
        yield b""  # noqa: unreachable — keeps this an async generator for the protocol


class _PrimaryFailAfterFirstFrame:
    """Yields one frame then errors — architecture forbids switching engines mid-utterance."""

    async def stop(self) -> None:
        pass

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        del text
        yield b"\x01\x00" * 80
        raise RuntimeError("primary failed mid-stream")


class _FallbackSpy:
    def __init__(self) -> None:
        self.calls = 0

    async def stop(self) -> None:
        pass

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        self.calls += 1
        del text
        yield b"\x02\x00" * 80


@pytest.mark.asyncio
async def test_tts_fallback_only_before_first_audio() -> None:
    fb = _FallbackSpy()
    eng = TieredTtsEngine(_PrimaryFailBeforeAudio(), fb)  # type: ignore[arg-type]
    out = [x async for x in eng.synthesize_utterance_pcm("hi")]
    assert out and fb.calls == 1


@pytest.mark.asyncio
async def test_tts_no_fallback_mid_utterance_after_first_frame() -> None:
    fb = _FallbackSpy()
    eng = TieredTtsEngine(_PrimaryFailAfterFirstFrame(), fb)  # type: ignore[arg-type]
    it = eng.synthesize_utterance_pcm("hi")
    first = await it.__anext__()
    assert first
    with pytest.raises(RuntimeError, match="mid-stream"):
        async for _ in it:
            pass
    assert fb.calls == 0


@pytest.mark.asyncio
async def test_room_hand_raise_request_alone_does_not_enable_speech() -> None:
    """Scenario 20: approval arms speech; request alone is not enough (`architecture.md` §7.3)."""
    log = EngineCallLog()
    n = _Notifier()
    orch = SessionOrchestrator(
        "s-room",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags(room_mode_enabled=True))
    await orch.ingest_control("hand_raise_request", {})
    assert orch.runtime.hand_raise_pending is True
    assert orch.runtime.room_speech_armed is False
    orch._last_user_utterance = "hello without prior approval path"  # noqa: SLF001
    await orch.on_end_of_turn()
    assert orch.runtime.primary == PrimaryState.ROOM_PASSIVE
    assert not any(c.startswith("audio.emit_pcm") for c in log.calls)

    await orch.ingest_control("hand_raise_approve", {})
    assert orch.runtime.room_speech_armed is True
    orch._last_user_utterance = "now speak once"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert any(c.startswith("audio.emit_pcm") for c in log.calls)
    assert orch.runtime.primary == PrimaryState.ROOM_PASSIVE


@pytest.mark.asyncio
async def test_hand_raise_reject_clears_pending() -> None:
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s-hr",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=_Notifier(),
    )
    await orch.apply_client_start(SessionFlags(room_mode_enabled=True))
    await orch.ingest_control("hand_raise_request", {})
    assert orch.runtime.hand_raise_pending is True
    await orch.ingest_control("hand_raise_reject", {})
    assert orch.runtime.hand_raise_pending is False
    assert orch.runtime.room_speech_armed is False


@pytest.fixture()
def client_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "p15.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("EXPORT_BASE_PATH", str(tmp_path / "exports"))
    monkeypatch.setenv("QDRANT_URL", "memory")
    clear_settings_cache()
    with TestClient(create_app()) as client:
        yield client


def test_manual_verify_honors_knowledge_flag(client_db: TestClient) -> None:
    """Release gate 17: manual verify can check rules + knowledge when requested."""
    sr = client_db.post("/api/v1/sessions", json={"title": "mv15"})
    assert sr.status_code == 201
    sid = sr.json()["id"]
    r = client_db.post(
        "/api/v1/review/manual-verify",
        json={
            "session_id": sid,
            "text": "hello",
            "mode": "selection",
            "include_rules": True,
            "include_knowledge": True,
            "source": "conversation_history",
        },
        headers={"X-Volta-Actor": "t"},
    )
    assert r.status_code == 200
    mv = r.json().get("manual_verify") or {}
    assert mv.get("check_knowledge") is True
    assert mv.get("display_only") is True
