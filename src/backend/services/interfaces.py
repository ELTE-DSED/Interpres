import asyncio
import logging
import os
from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator

import modal

logger = logging.getLogger(__name__)

MODAL_APP_NAME = os.environ.get("MODAL_APP_NAME")


class IsSkipInterface:
    def is_skip(self) -> bool:
        return False


class ModalInterface(IsSkipInterface):
    @property
    def service_name(self) -> str:
        return self.__class__.__name__

    def _get_service(self):
        return modal.Cls.from_name(MODAL_APP_NAME, self.service_name)()


class OCRInterface(ModalInterface, ABC):
    @abstractmethod
    async def process(self, image_input: bytes, *args) -> list[str]:
        """Process an image and return list of recognized text lines."""
        if not isinstance(image_input, bytes):
            return [f"[ERROR] Invalid image input type: {type(image_input)}. Please provide image as bytes."]

        try:
            logger.info(f"Calling Modal service {self.service_name}.process with args={args}...")

            # Call remote method
            result = await self._get_service().process.remote.aio(image_input, *args)
            logger.info(f"Modal {self.service_name} completed successfully")
            return result
        except Exception as e:
            logger.error(f"Modal call failed: {e}")
            return [f"[ERROR] Modal execution failed: {str(e)}"]


class CorrectionInterface(ModalInterface, ABC):
    @abstractmethod
    async def correct(self, lines: list[str]) -> list[str]:
        """Correct OCR errors in a list of text lines."""
        if not lines:
            return []

        try:
            non_empty = [line for line in lines if line.strip()]
            if not non_empty:
                return lines

            logger.info(
                f"Calling Modal CorrectionService.correct ({self.repo_id}) for {len(non_empty)} non-empty lines..."
            )
            corrected_batch = await self._get_service().correct.remote.aio(non_empty, self.repo_id)

            # Reconstruct full list preserving empty lines
            it = iter(corrected_batch)
            result = [next(it) if line.strip() else line for line in lines]

            logger.info("Modal ByT5 correction completed")
            return result
        except Exception as e:
            logger.error(f"Modal ByT5 correction failed: {e}")
            return [f"[ERROR] ByT5 correction failed: {str(e)}"]


class RAGInterface(ModalInterface, ABC):
    DEFAULT_TABLES = ["latin_dictionary", "latin_texts"]

    @abstractmethod
    async def retrieve(self, queries: list[str], collection_names: list[str] | None = None) -> list[dict]:
        """Retrieve structured context with metadata."""
        pass

    def _get_tables_to_search(self, collection_names: list[str] | None) -> list[str]:
        """Combine default tables with user-specific collection keys."""
        tables = list(self.DEFAULT_TABLES)
        if collection_names:
            for name in collection_names:
                if name not in tables:
                    tables.append(name)
        return tables


class LLMInterface(IsSkipInterface, ABC):
    @abstractmethod
    async def generate(self, prompt: str, image_input: bytes | None = None) -> AsyncGenerator[str, None]:
        """Generate a response with streaming — yields text chunks as they're generated."""
        yield  # pragma: no cover


class RerankingInterface(ModalInterface, ABC):
    @abstractmethod
    async def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        if not candidates:
            return []

        try:
            doc_texts = [c["text"] for c in candidates]
            scores = await asyncio.wait_for(
                self._get_service().rerank.remote.aio(query, doc_texts),
                timeout=30,  # fail fast on cold start, don't block pipeline
            )

            for i, candidate in enumerate(candidates):
                candidate["rerank_score"] = scores[i]

            candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        except TimeoutError:
            logger.warning("Re-ranking timed out (cold start?), using distance sort")
            candidates.sort(key=lambda x: x["distance"])
        except Exception as e:
            logger.warning(f"Re-ranking failed, falling back to distance sort: {e}")
            candidates.sort(key=lambda x: x["distance"])

        return candidates


class EmbeddingInterface(ModalInterface, ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        return await self._get_service().embed.remote.aio(texts)
