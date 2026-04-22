"""
Control ports for engines used by the session orchestrator (`architecture.md` §6).
"""

from __future__ import annotations

from typing import Protocol


class TTSControlPort(Protocol):
    async def stop(self) -> None:
        """Stop streaming TTS immediately (interruption cascade step 1)."""


class LLMControlPort(Protocol):
    async def cancel_generation(self) -> None:
        """Cancel in-flight token generation (interruption cascade step 2)."""


class AudioOutputPort(Protocol):
    async def emit_pcm(self, frame: bytes) -> None:
        """Send one PCM frame toward the browser / sink (`architecture.md` §6.3)."""

    async def flush_output(self) -> None:
        """Flush pending playback buffers in the audio gateway (step 3)."""
