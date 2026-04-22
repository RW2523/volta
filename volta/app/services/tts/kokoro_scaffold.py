"""Kokoro TTS fallback scaffold (`architecture.md` §6.12)."""

from __future__ import annotations

from app.services.tts.kyutai_scaffold import KyutaiTtsScaffold


class KokoroTtsScaffold(KyutaiTtsScaffold):
    """CPU-friendly fallback; same silent PCM scaffold until wired."""

    def __init__(self, log) -> None:
        super().__init__(log, label="kokoro")
