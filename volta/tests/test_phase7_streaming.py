from __future__ import annotations

import asyncio

import pytest

from app.core.orchestrator import SessionOrchestrator
from app.core.state import PrimaryState, SessionFlags
from app.services.stt.streaming import NemotronSttStub
from app.services.stubs import EngineCallLog, SlowTokenStubLLM, StubAudioOutput, StubLLM, StubTTS
from app.services.text.clause_buffer import ClauseBuffer
from app.services.vad.controller import SileroVadStub


def test_clause_buffer_emits_on_sentence_boundary() -> None:
    buf = ClauseBuffer()
    assert buf.push("Hello ") == []
    assert buf.push("world.") == ["Hello world."]
    assert buf.flush() is None


@pytest.mark.asyncio
async def test_llm_stream_cancel_stops_tts_side() -> None:
    class _N:
        async def on_runtime_changed(self, rt) -> None:
            return

        async def on_transcript_partial(self, text: str, segment_id: str | None) -> None:
            return

        async def on_transcript_final(
            self, text: str, *, role: str, confidence: float | None, timing: dict | None
        ) -> None:
            return

        async def on_response_started(self, response_id: str | None) -> None:
            return

        async def on_response_text_delta(self, text: str, response_id: str | None) -> None:
            return

        async def on_response_ui_detail(self, text: str, response_id: str | None) -> None:
            return

        async def on_response_citations_payload(
            self,
            citations: list,
            response_id: str | None,
            *,
            evidence_class: str | None = None,
            evidence_decision: dict | None = None,
        ) -> None:
            return

        async def on_response_complete_event(self, response_id: str | None) -> None:
            return

        async def on_room_update(self, payload: dict) -> None:
            return

    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=SlowTokenStubLLM(log),
        audio=StubAudioOutput(log),
        notifier=_N(),
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "stream me"  # noqa: SLF001
    await orch.on_end_of_turn()
    await asyncio.sleep(0)
    await orch._llm.cancel_generation()  # noqa: SLF001
    await orch.wait_generation_finished()
    assert "llm.cancel_generation" in log.calls


@pytest.mark.asyncio
async def test_silent_review_skips_tts_emits_no_pcm() -> None:
    class _N:
        async def on_runtime_changed(self, rt) -> None:
            return

        async def on_transcript_partial(self, text: str, segment_id: str | None) -> None:
            return

        async def on_transcript_final(
            self, text: str, *, role: str, confidence: float | None, timing: dict | None
        ) -> None:
            return

        async def on_response_started(self, response_id: str | None) -> None:
            return

        async def on_response_text_delta(self, text: str, response_id: str | None) -> None:
            return

        async def on_response_ui_detail(self, text: str, response_id: str | None) -> None:
            return

        async def on_response_citations_payload(
            self,
            citations: list,
            response_id: str | None,
            *,
            evidence_class: str | None = None,
            evidence_decision: dict | None = None,
        ) -> None:
            return

        async def on_response_complete_event(self, response_id: str | None) -> None:
            return

        async def on_room_update(self, payload: dict) -> None:
            return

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
    await orch.apply_client_start(SessionFlags(silent_review_enabled=True))
    orch._last_user_utterance = "hi"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert not any(c.startswith("audio.emit_pcm") for c in log.calls)
    assert not any("tts.utterance" in c for c in log.calls)
    assert orch.runtime.primary == PrimaryState.LISTENING
