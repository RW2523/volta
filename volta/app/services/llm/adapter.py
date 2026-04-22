from abc import ABC, abstractmethod


class LLMAdapter(ABC):
    """TensorRT-LLM worker client — implementation Phase 2+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
