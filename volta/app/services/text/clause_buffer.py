"""
Buffer streaming LLM characters and emit safe sentence/clause units for TTS handoff.

(`architecture.md` §6.11 sentence handoff, §6.12 streaming TTS.)
"""

from __future__ import annotations

import re

_BOUNDARY = re.compile(r"(?<=[.!?])\s+|(?<=\n)\s*")


def _first_sentence(buf: str) -> tuple[str | None, str]:
    """If a complete sentence exists at the start of buf, return (sentence, rest)."""
    if not buf:
        return None, buf
    m = _BOUNDARY.search(buf)
    if m is None:
        if buf.endswith((".", "!", "?")) and len(buf) > 1:
            return buf.strip(), ""
        return None, buf
    head = buf[: m.end()].strip()
    tail = buf[m.end() :]
    return head, tail


class ClauseBuffer:
    """Incremental sentence extraction from a token/chunk stream."""

    def __init__(self) -> None:
        self._buf = ""

    def push(self, chunk: str) -> list[str]:
        self._buf += chunk
        out: list[str] = []
        while True:
            sent, rest = _first_sentence(self._buf)
            if sent is None:
                break
            out.append(sent)
            self._buf = rest
        return out

    def flush(self) -> str | None:
        """Remaining text without a closing boundary (tail of stream)."""
        t = self._buf.strip()
        self._buf = ""
        return t or None
