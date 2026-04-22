"""
In-process stubs with call ordering logs (no real Nemotron / Kyutai / TensorRT).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from app.core.state import SessionFlags
from app.services.ports import AudioOutputPort, LLMControlPort, TTSControlPort
from app.services.rag.grounding_types import GroundingContext, KnowledgeGroundingPort


@dataclass
class EngineCallLog:
    calls: list[str] = field(default_factory=list)


class StubTTS(TTSControlPort):
    def __init__(self, log: EngineCallLog) -> None:
        self._log = log
        self._stop = asyncio.Event()

    async def stop(self) -> None:
        self._stop.set()
        self._log.calls.append("tts.stop")

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        """Minimal PCM scaffold for tests not using Kyutai/Kokoro tiered engine."""
        self._stop.clear()
        self._log.calls.append("tts.utterance_start")
        silent = b"\x00\x00" * 160
        for _ in range(3):
            if self._stop.is_set():
                break
            yield silent
            await asyncio.sleep(0)
        self._log.calls.append("tts.utterance_end")


class StubLLM(LLMControlPort):
    def __init__(self, log: EngineCallLog) -> None:
        self._log = log
        self._cancel = asyncio.Event()

    async def cancel_generation(self) -> None:
        self._cancel.set()
        self._log.calls.append("llm.cancel_generation")

    async def classify_route(self, text: str, flags: SessionFlags) -> str:
        """Tier-3 routing fallback (`architecture.md` §6.7) — stub disambiguation."""
        del flags
        self._log.calls.append("llm.classify_route")
        t = text.lower()
        if "knowledge test" in t:
            return "knowledge"
        if "note test" in t:
            return "transcript_note"
        return "casual_chat"

    async def stream_tokens(
        self,
        *,
        user_text: str,
        route: str | None,
        grounding: GroundingContext | None = None,
    ) -> AsyncIterator[str]:
        """Short dev stream; cancelled via `cancel_generation`."""
        self._cancel.clear()
        r = route or "casual_chat"
        if grounding is None:
            reply = f"StubLLM({r}): {user_text[:60]!r}. Done."
        elif grounding.evidence_class == "none":
            reply = (
                "I do not have enough information in the local knowledge base to answer that confidently. "
                f"StubLLM({r})."
            )
        elif grounding.evidence_class == "weak":
            reply = (
                "This would be tentative only; I cannot confirm details from weak local matches. "
                f"StubLLM({r}): {user_text[:40]!r}."
            )
        elif grounding.evidence_class == "partial":
            reply = (
                "There is only partial support in the indexed documents, so treat this as preliminary. "
                f"StubLLM({r}): {user_text[:40]!r}."
            )
        else:
            reply = f"StubLLM grounded({r}): {user_text[:50]!r}. Done."
        for w in reply.split():
            if self._cancel.is_set():
                break
            yield w + " "
            await asyncio.sleep(0)


class SlowTokenStubLLM(StubLLM):
    """
    Yields many delayed chunks without sentence boundaries so tests can interrupt
    while still in GENERATING (no TTS / SPEAKING yet).
    """

    async def stream_tokens(
        self,
        *,
        user_text: str,
        route: str | None,
        grounding: GroundingContext | None = None,
    ) -> AsyncIterator[str]:
        self._cancel.clear()
        del user_text, route, grounding
        for _ in range(200):
            if self._cancel.is_set():
                break
            yield "tok "
            await asyncio.sleep(0.02)


class StubKnowledgeGrounding(KnowledgeGroundingPort):
    """Test double: fixed grounding outcome."""

    def __init__(self, ctx: GroundingContext) -> None:
        self._ctx = ctx

    async def build(self, *, query: str, session_id: str) -> GroundingContext:
        del query, session_id
        return self._ctx


class StubAudioOutput(AudioOutputPort):
    def __init__(self, log: EngineCallLog) -> None:
        self._log = log

    async def emit_pcm(self, frame: bytes) -> None:
        self._log.calls.append(f"audio.emit_pcm:{len(frame)}")

    async def flush_output(self) -> None:
        self._log.calls.append("audio.flush_output")
