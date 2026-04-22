"""
Per-utterance primary/fallback selection (`architecture.md` §6.12: fallback per utterance).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from app.services.tts.protocol import TTSSynthesisPort

logger = logging.getLogger(__name__)


class TieredTtsEngine:
    """
    Primary Kyutai, fallback Kokoro (`architecture.md` §6.12).

    Fallback is used only if the primary fails **before** the first audio frame is
    produced. After audio has started, primary failures propagate (no mid-utterance
    engine switch).
    """

    def __init__(self, primary: TTSSynthesisPort, fallback: TTSSynthesisPort) -> None:
        self._primary = primary
        self._fallback = fallback

    async def stop(self) -> None:
        await self._primary.stop()
        await self._fallback.stop()

    async def synthesize_utterance_pcm(self, text: str) -> AsyncIterator[bytes]:
        primary_it = self._primary.synthesize_utterance_pcm(text)
        try:
            first = await primary_it.__anext__()
        except StopAsyncIteration:
            return
        except Exception:
            logger.exception("primary TTS failed before first audio; using fallback for full utterance")
            async for frame in self._fallback.synthesize_utterance_pcm(text):
                yield frame
            return

        yield first
        try:
            async for frame in primary_it:
                yield frame
        except Exception:
            logger.exception("primary TTS failed after audio started; not switching to fallback mid-utterance")
            raise
