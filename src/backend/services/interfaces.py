from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from typing import Any


class OCRInterface(ABC):
    @abstractmethod
    async def process_image(self, image_input: Any) -> list[str]:
        """Process an image and return list of recognized text lines."""
        pass


class CorrectionInterface(ABC):
    @abstractmethod
    async def correct_text(self, lines: list[str]) -> list[str]:
        """Correct OCR errors in a list of text lines."""
        pass


class RAGInterface(ABC):
    @abstractmethod
    async def retrieve_context(self, query: str, collection_names: list[str] | None = None) -> list[str]:
        """Retrieve relevant context for a query from specific collections."""
        pass


class LLMInterface(ABC):
    @abstractmethod
    async def generate_response(self, prompt: str) -> AsyncGenerator[str, None]:
        """Generate a response with streaming — yields text chunks as they're generated."""
        yield  # pragma: no cover
