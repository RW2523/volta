from abc import ABC, abstractmethod


class RAGAdapter(ABC):
    """Docling / Qdrant / rerank pipeline — implementation Phase 3+."""

    @abstractmethod
    async def ready(self) -> bool:
        raise NotImplementedError
