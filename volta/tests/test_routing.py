from __future__ import annotations

import pytest

from app.core.orchestrator import SessionOrchestrator
from app.core.state import PrimaryState, SessionFlags
from app.policy.output import ConversationOutputPolicy
from app.routing.classifier import HeuristicLightweightClassifier
from app.routing.deterministic import DeterministicRouter
from app.routing.pipeline import QueryRouter
from app.routing.types import RoutingContext
from app.services.stt.streaming import NemotronSttStub
from app.services.stubs import EngineCallLog, StubAudioOutput, StubLLM, StubTTS
from app.services.vad.controller import SileroVadStub


@pytest.mark.asyncio
async def test_wake_phrase_tier1_room_control() -> None:
    ctx = RoutingContext.from_wake_phrase("computer")
    d = await QueryRouter().route("computer", SessionFlags(), ctx)
    assert d.route == "room_control"
    assert d.tier == "deterministic"


@pytest.mark.asyncio
async def test_deterministic_stop_is_command_no_llm_fallback() -> None:
    log = EngineCallLog()
    llm = StubLLM(log)
    router = QueryRouter(deterministic=DeterministicRouter(), llm_fallback=llm)
    d = await router.route("stop", SessionFlags(), RoutingContext())
    assert d.route == "command"
    assert d.tier == "deterministic"
    assert d.llm_fallback_used is False
    assert d.retrieval_needed is False
    assert "llm.classify_route" not in log.calls


@pytest.mark.asyncio
async def test_casual_chat_does_not_request_retrieval() -> None:
    log = EngineCallLog()
    llm = StubLLM(log)
    router = QueryRouter(deterministic=DeterministicRouter(), llm_fallback=llm)
    d = await router.route("hey there", SessionFlags(), RoutingContext())
    assert d.route == "casual_chat"
    assert d.retrieval_needed is False
    assert d.llm_fallback_used is False


@pytest.mark.asyncio
async def test_transcript_note_prefix_deterministic() -> None:
    log = EngineCallLog()
    router = QueryRouter(deterministic=DeterministicRouter(), llm_fallback=StubLLM(log))
    d = await router.route("note this: remember the budget cap", SessionFlags(), RoutingContext())
    assert d.route == "transcript_note"
    assert d.tier == "deterministic"
    assert d.retrieval_needed is False


@pytest.mark.asyncio
async def test_knowledge_classifier_not_llm_when_clear() -> None:
    log = EngineCallLog()
    llm = StubLLM(log)
    router = QueryRouter(deterministic=DeterministicRouter(), llm_fallback=llm)
    d = await router.route("what is photosynthesis", SessionFlags(), RoutingContext())
    assert d.route == "knowledge"
    assert d.tier == "classifier"
    assert d.retrieval_needed is True
    assert d.llm_fallback_used is False
    assert "llm.classify_route" not in log.calls


@pytest.mark.asyncio
async def test_ambiguous_invokes_llm_fallback() -> None:
    log = EngineCallLog()
    llm = StubLLM(log)
    clf = HeuristicLightweightClassifier()
    router = QueryRouter(deterministic=DeterministicRouter(), classifier=clf, llm_fallback=llm)
    d = await router.route("turn the volume up unexpectedly", SessionFlags(), RoutingContext())
    assert d.tier == "llm_fallback"
    assert d.llm_fallback_used is True
    assert "llm.classify_route" in log.calls


@pytest.mark.asyncio
async def test_llm_fallback_can_return_knowledge() -> None:
    log = EngineCallLog()
    llm = StubLLM(log)
    clf = HeuristicLightweightClassifier()
    router = QueryRouter(deterministic=DeterministicRouter(), classifier=clf, llm_fallback=llm)
    d = await router.route("something ambiguous knowledge test please", SessionFlags(), RoutingContext())
    assert d.route == "knowledge"
    assert d.retrieval_needed is True


def test_silent_review_is_output_policy_not_route() -> None:
    pol = ConversationOutputPolicy.for_route("casual_chat", SessionFlags(silent_review_enabled=True))
    assert pol.allow_spoken_response is False
    assert pol.invoke_retrieval is False
    pol_k = ConversationOutputPolicy.for_route("knowledge", SessionFlags(silent_review_enabled=True))
    assert pol_k.allow_spoken_response is False
    assert pol_k.invoke_retrieval is True


@pytest.mark.asyncio
async def test_orchestrator_end_of_turn_routes_before_generating() -> None:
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
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "hello"  # noqa: SLF001
    await orch.on_end_of_turn()
    assert orch.runtime.last_route == "casual_chat"
    assert orch.runtime.retrieval_requested is False
    await orch.wait_generation_finished()
    assert orch.runtime.primary == PrimaryState.LISTENING


@pytest.mark.asyncio
async def test_orchestrator_voice_stop_bypasses_generation() -> None:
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
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "stop"  # noqa: SLF001
    await orch.on_end_of_turn()
    assert orch.runtime.primary == PrimaryState.LISTENING
    assert orch.runtime.last_route == "command"
    assert "llm.classify_route" not in log.calls
