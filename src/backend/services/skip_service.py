"""
Unified Skip Service.
Implements a single service that can be used as a no-op for OCR, Correction, and RAG.
"""

from collections.abc import AsyncGenerator

from .interfaces import CorrectionInterface, LLMInterface, OCRInterface, RAGInterface


class SkipService(OCRInterface, CorrectionInterface, RAGInterface, LLMInterface):
    """
    A universal Skip Service that implements all interfaces with no-op behavior.
    Can be used to bypass any stage of the pipeline.
    """

    # OCR Interface
    async def process(self, image_input: bytes) -> list[str]:
        """Return empty list for OCR skip."""
        return []

    # Correction Interface
    async def correct(self, lines: list[str]) -> list[str]:
        """Return input lines unchanged for Correction skip."""
        return lines

    # RAG Interface
    async def retrieve(self, queries: list[str], collection_names: list[str] | None = None) -> list[dict]:
        """Return empty list for RAG skip."""
        return []

    # LLM Interface
    async def generate(self, prompt: str, image_input: bytes | None = None) -> AsyncGenerator[str, None]:
        """Yield empty string for LLM skip."""
        yield ""

    def is_skip(self) -> bool:
        return True
