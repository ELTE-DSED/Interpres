"""
RAG Service implementations.

Pipeline: over-fetch (15/table) → deduplicate → re-rank (cross-encoder) → top 5/table
"""

import logging
import os

import lancedb
from src.backend.db.collections import get_enabled_collections_for_user

from .interfaces import EmbeddingInterface, RAGInterface, RerankingInterface
from .skip_service import SkipService

_logger = logging.getLogger(__name__)

APP_NAME = os.environ.get("MODAL_APP_NAME")
LANCEDB_PATH = os.environ.get("LANCEDB_PATH")


# Global DB connection cache to avoid reconnecting to S3 on every request
_db_instance = None


class RerankingService(RerankingInterface):
    async def rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        return await super().rerank(query, candidates)


class EmbeddingService(EmbeddingInterface):
    async def embed(self, texts: list[str]) -> list[list[float]]:
        return await super().embed(texts)


class RAGService(RAGInterface):
    OVERFETCH_LIMIT = 15
    FINAL_LIMIT = 3

    def __init__(self):
        self.reranking_service = RerankingService()
        self.embedding_service = EmbeddingService()

    def _get_db(self):
        global _db_instance
        if _db_instance is None:
            _logger.info("Initializing global LanceDB connection to S3...")
            _db_instance = lancedb.connect(LANCEDB_PATH)
        return _db_instance

    async def retrieve(
        self,
        queries: list[str],
        collection_names: list[str] | None = None,
    ) -> list[dict]:
        """
        Multi-query retrieval with cross-encoder re-ranking.
        Embeddings via Modal, vector search via local LanceDB.
        """
        queries = [q for q in queries if q and q.strip()]
        if not queries:
            return []

        # Embed all queries in one Modal call
        all_vecs = await self.embedding_service.embed(queries)
        if not all_vecs:
            return []

        tables = self._get_tables_to_search(collection_names)
        if not tables:
            return []

        # Use cached LanceDB connection
        db = self._get_db()
        existing_tables = set(db.table_names())

        all_results = []
        for query_vec in all_vecs:
            for table_name in tables:
                if table_name not in existing_tables:
                    continue
                try:
                    table = db.open_table(table_name)
                    rows = table.search(query_vec).limit(self.OVERFETCH_LIMIT).to_list()
                    for row in rows:
                        all_results.append(
                            {
                                "text": row.get("text", ""),
                                "source": row.get("source", "Unknown"),
                                "table": table_name,
                                "distance": row.get("_distance", 0.0),
                            }
                        )
                except Exception as e:
                    _logger.warning(f"Search failed for table '{table_name}': {e}")

        # Deduplicate by text content, keeping best distance
        seen = {}
        for r in all_results:
            key = r["text"]
            if key not in seen or r["distance"] < seen[key]["distance"]:
                seen[key] = r
        deduped = list(seen.values())

        if not deduped:
            return []

        # Re-rank using primary query (first query = OCR text)
        reranked = await self.reranking_service.rerank(queries[0], deduped)

        # Keep top N per table type for diversity
        dict_results = []
        text_results = []
        for r in reranked:
            if r["table"] == "latin_dictionary" and len(dict_results) < self.FINAL_LIMIT:
                dict_results.append(r)
            elif len(text_results) < self.FINAL_LIMIT:
                text_results.append(r)

        return dict_results + text_results


def get_rag_service(model_id: str) -> RAGInterface:
    if model_id == "skip":
        return SkipService()
    if model_id == "lancedb":
        return RAGService()
    raise ValueError(f"Unsupported RAG model_id: '{model_id}'")


def get_user_collection_names(user_id: str) -> list[str]:
    """Get collection names for user's enabled collections."""
    collections = get_enabled_collections_for_user(user_id)
    return [c["collection_key"] for c in collections]
