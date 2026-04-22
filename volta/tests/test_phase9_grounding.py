from __future__ import annotations

from typing import cast

import pytest

from app.core.orchestrator import SessionOrchestrator
from app.core.state import PrimaryState, SessionFlags
from app.policy.evidence import classify_evidence
from app.services.rag.citations import citation_from_hit
from app.services.rag.grounding_types import EvidenceClass, GroundingContext
from app.services.rag.rerank import RankedHit
from app.services.stt.streaming import NemotronSttStub
from app.services.stubs import EngineCallLog, StubAudioOutput, StubKnowledgeGrounding, StubLLM, StubTTS
from app.services.vad.controller import SileroVadStub


class _CapNotifier:
    def __init__(self) -> None:
        self.text = ""
        self.last_citations: list | None = None
        self.last_evidence_class: str | None = None
        self.last_evidence_decision: dict | None = None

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
        self.text += text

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
        self.last_citations = list(citations)
        self.last_evidence_class = evidence_class
        self.last_evidence_decision = evidence_decision

    async def on_response_complete_event(self, response_id: str | None) -> None:
        return

    async def on_room_update(self, payload: dict) -> None:
        return


class SpyGrounding:
    def __init__(self, ctx: GroundingContext) -> None:
        self.calls = 0
        self._ctx = ctx

    async def build(self, *, query: str, session_id: str) -> GroundingContext:
        self.calls += 1
        del query, session_id
        return self._ctx


@pytest.mark.asyncio
async def test_casual_route_does_not_call_knowledge_grounding() -> None:
    spy = SpyGrounding(
        GroundingContext(
            evidence_class="grounded",
            citations=[{"document_name": "X"}],
            evidence_decision={"class": "grounded"},
            evidence_used={},
            context_text="",
        )
    )
    n = _CapNotifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
        knowledge_grounding=spy,
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "hello there"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert spy.calls == 0
    assert orch.runtime.primary == PrimaryState.LISTENING
    assert n.last_evidence_class is None


@pytest.mark.asyncio
async def test_knowledge_route_invokes_grounding_citations_and_notifier() -> None:
    ctx = GroundingContext(
        evidence_class="grounded",
        citations=[
            {
                "document_id": "d1",
                "document_name": "Manual.pdf",
                "chunk_index": 2,
                "page_number": 4,
                "section_title": "Intro",
                "snippet": "alpha beta",
                "confidence": 0.91,
            }
        ],
        evidence_decision={"class": "grounded", "top_score": 0.9},
        evidence_used={"hits": 3},
        context_text="excerpt",
    )
    spy = SpyGrounding(ctx)
    n = _CapNotifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
        knowledge_grounding=spy,
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "what is photosynthesis"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert spy.calls == 1
    assert n.last_evidence_class == "grounded"
    assert n.last_citations and n.last_citations[0]["document_name"] == "Manual.pdf"
    assert n.last_evidence_decision is not None and n.last_evidence_decision.get("class") == "grounded"
    assert "grounded" in n.text


@pytest.mark.parametrize(
    ("evidence_class", "needle"),
    [
        ("none", "do not have enough information"),
        ("weak", "tentative"),
        ("partial", "partial support"),
        ("grounded", "StubLLM grounded"),
    ],
)
@pytest.mark.asyncio
async def test_stub_llm_uncertainty_by_evidence(evidence_class: str, needle: str) -> None:
    ctx = GroundingContext(
        evidence_class=cast(EvidenceClass, evidence_class),
        citations=[{"document_name": "D"}],
        evidence_decision={"class": evidence_class},
        evidence_used={},
        context_text="",
    )
    n = _CapNotifier()
    log = EngineCallLog()
    orch = SessionOrchestrator(
        "s1",
        vad=SileroVadStub(),
        stt=NemotronSttStub(),
        tts=StubTTS(log),
        llm=StubLLM(log),
        audio=StubAudioOutput(log),
        notifier=n,
        knowledge_grounding=StubKnowledgeGrounding(ctx),
    )
    await orch.apply_client_start(SessionFlags())
    orch._last_user_utterance = "what is photosynthesis"  # noqa: SLF001
    await orch.on_end_of_turn()
    await orch.wait_generation_finished()
    assert needle.lower() in n.text.lower()


def test_classify_evidence_brackets() -> None:
    cls, meta = classify_evidence([0.9, 0.4])
    assert cls == "grounded"
    assert meta["top_score"] == 0.9
    cls2, _ = classify_evidence([0.56, 0.5, 0.49])
    assert cls2 == "partial"
    cls3, _ = classify_evidence([0.3, 0.1])
    assert cls3 == "weak"
    cls4, _ = classify_evidence([0.1])
    assert cls4 == "none"


def test_citation_payload_shape() -> None:
    hit = RankedHit(
        score=0.88,
        payload={
            "document_id": "u1",
            "document_name": "Doc",
            "chunk_index": 1,
            "page_number": 2,
            "section_title": "S",
            "text": "long " * 100,
            "char_start": 0,
            "char_end": 10,
            "page_anchor": "p2",
        },
        qdrant_score=0.85,
    )
    c = citation_from_hit(hit, 0)
    assert c["document_name"] == "Doc"
    assert c["chunk_index"] == 1
    assert "snippet" in c and c["preview"]["page_anchor"] == "p2"
    assert "confidence" in c
