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
    Searches both the global 'vectors' table and per-collection tables.
    """

    GLOBAL_TABLE = "vectors"
    TIMEOUT_SECONDS = 45  # 45 second timeout for cold starts on Modal

    def __init__(self):
        db_path = os.environ.get(
            "LANCEDB_PATH",
            str(Path(__file__).resolve().parent.parent.parent.parent / "lancedb_data"),
        )
        self.db = lancedb.connect(db_path)

    async def _retrieve_with_timeout(
        self, query: str, limit: int, collection_names: list[str] | None = None,
    ) -> list[str]:
        """Embed query via Modal and search LanceDB tables."""
        EmbeddingProcessor = modal.Cls.from_name("interpres-backend", "EmbeddingProcessor")
        processor = EmbeddingProcessor()

        query_vec = await processor.generate_embeddings.remote.aio([query])

        if not query_vec:
            return []

        existing_tables = set(self.db.table_names())

        # Determine which tables to search
        tables_to_search = []
        if self.GLOBAL_TABLE in existing_tables:
            tables_to_search.append(self.GLOBAL_TABLE)
        if collection_names:
            for name in collection_names:
                if name in existing_tables and name != self.GLOBAL_TABLE:
                    tables_to_search.append(name)

        if not tables_to_search:
            return []

        # Search each table and merge results
        all_results = []
        for table_name in tables_to_search:
            try:
                table = self.db.open_table(table_name)
                rows = table.search(query_vec[0]).limit(limit).to_list()
                for row in rows:
                    source = row.get("source", "Unknown")
                    text = row.get("text", "")
                    distance = row.get("_distance", float("inf"))
                    all_results.append((distance, f"**[Source: {source}]** {text}"))
            except Exception as e:
                _logger.warning(f"Failed to search table '{table_name}': {e}")

        # Sort by distance and return top results
        all_results.sort(key=lambda x: x[0])
        return [text for _, text in all_results[:limit]]

    async def retrieve_context(
        self, 
        query: str, 
        collection_names: list[str] | None = None, 
        limit: int = 5
    ) -> list[str]:
        if not query or not query.strip():
            return []

        try:
            results = await asyncio.wait_for(
                self._retrieve_with_timeout(query, limit, collection_names),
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
