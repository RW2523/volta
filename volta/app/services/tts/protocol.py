from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from app.services.ports import TTSControlPort


class TTSSynthesisPort(TTSControlPort, Protocol):
    """Kyutai/Kokoro-style streaming PCM (`architecture.md` §6.12)."""

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        """Yield int16 mono LE PCM frames @ 16 kHz for one spoken clause/utterance."""
