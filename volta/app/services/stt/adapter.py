from abc import ABC, abstractmethod


class STTAdapter(ABC):
    """
    Nemotron streaming ASR worker client (`STT_SERVICE_URL`).
    Liveness is reported via `GET /api/v1/health` until streaming is wired.
    """

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
