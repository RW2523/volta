"""WebSocket endpoints."""

from app.ws.audio import router as ws_audio_router

__all__ = ["ws_audio_router"]
