import asyncio

import pytest

from app.core.orchestrator import SessionOrchestrator
from app.core.state import PrimaryState, SessionFlags
from app.services.stt.streaming import NemotronSttStub, STTStreamingPort, SttFinal, SttPartial
from app.services.stubs import EngineCallLog, SlowTokenStubLLM, StubAudioOutput, StubLLM, StubTTS
from app.services.vad.controller import EmittingVadStub, SileroVadStub


class _Notifier:
    def __init__(self) -> None:
        self.states: list[str] = []

    async def on_runtime_changed(self, rt) -> None:
        self.states.append(rt.primary.value)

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


@pytest.mark.asyncio
async def test_mode_switch_updates_source_preview_open_flag() -> None:
    n = _Notifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    assert orch.runtime.flags.source_preview_open is False
    await orch.ingest_control("mode_switch", {"source_preview_open": True})
    assert orch.runtime.flags.source_preview_open is True
    await orch.ingest_control("mode_switch", {"source_preview_open": False})
    assert orch.runtime.flags.source_preview_open is False


@pytest.mark.asyncio
async def test_end_of_turn_listening_to_processing() -> None:
    n = _Notifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    assert orch.runtime.primary == PrimaryState.LISTENING
    await orch.on_end_of_turn()
    assert orch.runtime.primary == PrimaryState.PROCESSING


@pytest.mark.asyncio
async def test_full_pipeline_generating_speaking_complete() -> None:
    n = _Notifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "hello pipeline"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert orch.runtime.primary == PrimaryState.LISTENING
    assert "tts.stop" not in log.calls
    assert any(c.startswith("audio.emit_pcm") for c in log.calls)


@pytest.mark.asyncio
async def test_interruption_cascade_order() -> None:
    n = _Notifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=SlowTokenStubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "say something long"  # noqa: SLF001
    await orch.on_end_of_turn()
    await asyncio.sleep(0.02)
    assert orch.runtime.primary in (PrimaryState.GENERATING, PrimaryState.SPEAKING)
    await orch.ingest_control("interrupt", {})
    await orch.wait_generation_finished()
    i = log.calls.index("tts.stop")
    assert log.calls[i : i + 3] == ["tts.stop", "llm.cancel_generation", "audio.flush_output"]
    assert orch.runtime.primary == PrimaryState.LISTENING
    assert orch.runtime.interrupted_turns_logged == 1


@pytest.mark.asyncio
async def test_priority_p3_cleared_on_interrupt() -> None:
    n = _Notifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    await orch.ingest_control("notes_save", {"id": 1})
    # P3 is drained immediately while LISTENING; simulate backlog for preempt semantics.
    orch._q3.append(("notes_save", {"id": 2}))  # noqa: SLF001
    assert len(orch._q3) == 1
    await orch.ingest_control("interrupt", {})
    assert len(orch._q3) == 0  # noqa: SLF001


@pytest.mark.asyncio
async def test_vad_end_of_turn_drives_processing() -> None:
    n = _Notifier()
    log = EngineCallLog()
    vad = EmittingVadStub(emit_after_frames=2)
    orch = SessionOrchestrator(
        "s1",
        vad=vad,
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    await orch.feed_pcm(b"\x00\x01" * 128)
    await orch.feed_pcm(b"\x00\x01" * 128)
    assert orch.runtime.primary == PrimaryState.PROCESSING


@pytest.mark.asyncio
async def test_stt_events_forwarded() -> None:
    class _Stt(STTStreamingPort):
        def reset_utterance(self) -> None:
            return

        async def ingest_pcm(self, _frame: bytes) -> list:
            return [
                SttPartial(text="hel", confidence=0.5),
                SttFinal(text="hello", confidence=0.9, timing={"a": 1}),
            ]

    partials: list[str] = []
    finals: list[str] = []

    class N2(_Notifier):
        async def on_transcript_partial(self, text: str, segment_id: str | None) -> None:
            partials.append(text)

        async def on_transcript_final(
            self, text: str, *, role: str, confidence: float | None, timing: dict | None
        ) -> None:
            finals.append(text)

    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=_Stt(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=N2(),
    )
    await orch.apply_client_start(SessionFlags())
    await orch.feed_pcm(b"x")
    assert partials == ["hel"]
    assert finals == ["hello"]


@pytest.mark.asyncio
async def test_mute_cascade_when_speaking() -> None:
    n = _Notifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=SlowTokenStubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "speak"  # noqa: SLF001
    await orch.on_end_of_turn()
    await asyncio.sleep(0.02)
    log.calls.clear()
    await orch.ingest_control("mute", {})
    await orch.wait_generation_finished()
    i = log.calls.index("tts.stop")
    assert log.calls[i : i + 3] == ["tts.stop", "llm.cancel_generation", "audio.flush_output"]
    assert orch.runtime.muted is True


@pytest.mark.asyncio
async def test_transcript_hooks_stt_and_interruption() -> None:
    calls: list[str] = []

    class _Hooks:
        async def on_stt_partial(self, ev: SttPartial) -> None:
            calls.append(f"p:{ev.text}")

        async def on_stt_final_user(self, ev: SttFinal) -> None:
            calls.append(f"f:{ev.text}")

        async def on_interruption(self, reason: str) -> None:
            calls.append(f"i:{reason}")

        async def on_latency(self, stage: str, ms: float, meta: dict | None) -> None:
            calls.append(f"l:{stage}")

        async def on_user_turn_routed(self, utterance: str, route: str) -> None:
            calls.append(f"route:{route}:{utterance}")

        async def on_assistant_response_complete(
            self,
            *,
            content: str,
            route: str | None,
            citations: list | None = None,
            evidence_decision: dict | None = None,
            evidence_used: dict | None = None,
        ) -> None:
            del content, route, citations, evidence_decision, evidence_used

    class _SttEmit(STTStreamingPort):
        def reset_utterance(self) -> None:
            return

        async def ingest_pcm(self, _frame: bytes) -> list:
            return [
                SttPartial(text="a", confidence=None),
                SttFinal(text="ab", confidence=0.8, timing=None),
            ]

    n = _Notifier()
    log = EngineCallLog()
    hooks = _Hooks()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=_SttEmit(),
        tts=StubTTS(log),
        llm=SlowTokenStubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
        transcript_hooks=hooks,
    )
    await orch.apply_client_start(SessionFlags())
    await orch.feed_pcm(b"x")
    assert calls[:2] == ["p:a", "f:ab"]

    calls.clear()
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "ab"  # noqa: SLF001
    await orch.on_end_of_turn()
    await asyncio.sleep(0.02)
    await orch.ingest_control("interrupt", {})
    await orch.wait_generation_finished()
    assert any(c.startswith("i:interrupt") for c in calls)
