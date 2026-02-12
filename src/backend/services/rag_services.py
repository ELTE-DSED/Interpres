"""
RAG Service implementations.
"""

import asyncio
import logging
import os
from pathlib import Path

import lancedb
import modal

from db.collections import get_enabled_collections_for_user

from .interfaces import RAGInterface

_logger = logging.getLogger(__name__)


class SkipRAGService(RAGInterface):
    """Skip RAG - return empty context."""

    async def retrieve_context(self, query: str, collection_names: list[str] | None = None) -> list[str]:
        return []


class RAGService(RAGInterface):
    """
    Local LanceDB RAG Service.
    Queries local LanceDB for context, uses Modal only for embedding the query.
    """

    TABLE_NAME = "vectors"
    TIMEOUT_SECONDS = 45  # 45 second timeout for cold starts on Modal

    def __init__(self):
        db_path = os.environ.get(
            "LANCEDB_PATH",
            str(Path(__file__).resolve().parent.parent.parent.parent / "lancedb_data"),
        )
        self.db = lancedb.connect(db_path)

    async def _retrieve_with_timeout(self, query: str, limit: int) -> list[str]:
        """Internal method with actual retrieval logic."""
        EmbeddingProcessor = modal.Cls.from_name("interpres-backend", "EmbeddingProcessor")
        processor = EmbeddingProcessor()

        query_vec = await processor.generate_embeddings.remote.aio([query])

        if not query_vec:
            return []

        table = self.db.open_table("vectors")
        results = table.search(query_vec[0]).limit(limit).to_list()

        formatted = []
        for row in results:
            source = row.get("source", "Unknown")
            text = row.get("text", "")
            formatted.append(f"**[Source: {source}]** {text}")

        return formatted

    async def retrieve_context(
        self, 
        query: str, 
        collection_names: list[str] | None = None, 
        limit: int = 5
    ) -> list[str]:
        if not query or not query.strip():
            return []

        try:
            # Add timeout to prevent hanging the entire pipeline
            results = await asyncio.wait_for(
                self._retrieve_with_timeout(query, limit),
                timeout=self.TIMEOUT_SECONDS
            )
            return results
        except TimeoutError:
            _logger.error(f"Retrieval timed out after {self.TIMEOUT_SECONDS}s, returning []")
            return []
        except Exception as e:
            _logger.error(f"[RAG ERROR] Error in LanceDB RAG: {e}")
            import traceback
            traceback.print_exc()
            return []


def get_rag_service(model_id: str = "lancedb") -> RAGInterface:
    """Factory to get RAG service by model ID."""
    if model_id == "skip":
        return SkipRAGService()
    if model_id == "lancedb":
        return RAGService()
    raise ValueError(f"Unsupported RAG model_id: '{model_id}'")


def get_user_collection_names(user_id: str) -> list[str]:
    """Get collection names for user's enabled collections."""
    collections = get_enabled_collections_for_user(user_id)
    return [c["collection_key"] for c in collections]
