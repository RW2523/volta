from abc import ABC, abstractmethod


class AudioGatewayAdapter(ABC):
    """Process-local audio path; worker integration Phase 2+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
