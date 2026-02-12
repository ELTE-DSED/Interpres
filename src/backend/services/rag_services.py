"""
RAG Service implementations.

Pipeline: over-fetch (15/table) → deduplicate → re-rank (cross-encoder) → top 5/table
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

APP_NAME = "interpres-backend"


class SkipRAGService(RAGInterface):
    """Skip RAG - return empty context."""

    async def retrieve_context(self, query: str, collection_names: list[str] | None = None) -> list[str]:
        return []


class RAGService(RAGInterface):
    """
    LanceDB RAG with multi-query retrieval and cross-encoder re-ranking.

    Flow:
      1. Embed queries via Modal (bi-encoder)
      2. Over-fetch 15 candidates per table
      3. Deduplicate by text
      4. Re-rank all candidates with cross-encoder on Modal
      5. Keep top 5 per table type (dictionary vs texts)
    """

    DEFAULT_TABLES = ["latin_dictionary", "latin_texts"]
    TIMEOUT_SECONDS = 60
    OVERFETCH_LIMIT = 15  # candidates per table before re-ranking
    FINAL_LIMIT = 5  # results per table type after re-ranking

    def __init__(self):
        db_path = os.environ.get(
            "LANCEDB_PATH",
            str(Path(__file__).resolve().parent.parent.parent.parent / "lancedb_data"),
        )
        self.db = lancedb.connect(db_path)

    def _get_tables_to_search(self, collection_names: list[str] | None) -> list[str]:
        existing = set(self.db.table_names())
        tables = []
        
        # Always include default tables if they exist
        for name in self.DEFAULT_TABLES:
            if name in existing:
                tables.append(name)
                
        # Include requested user collections
        if collection_names:
            for name in collection_names:
                if name in existing and name not in tables:
                    tables.append(name)
        return tables

    async def _search_tables(self, query_vec: list[float], tables: list[str]) -> list[dict]:
        results = []
        for table_name in tables:
            try:
                table = self.db.open_table(table_name)
                rows = table.search(query_vec).limit(self.OVERFETCH_LIMIT).to_list()
                for row in rows:
                    results.append(
                        {
                            "table": table_name,
                            "source": row.get("source", "Unknown"),
                            "text": row.get("text", ""),
                            "distance": row.get("_distance", float("inf")),
                        }
                    )
            except Exception as e:
                _logger.warning(f"Failed to search table '{table_name}': {e}")
        return results

    async def _rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        """Re-rank candidates using cross-encoder on Modal. Falls back to distance sort."""
        if not candidates:
            return []

        try:
            reranker = modal.Cls.from_name(APP_NAME, "CrossEncoderReranker")()
            doc_texts = [c["text"] for c in candidates]
            scores = await asyncio.wait_for(
                reranker.rerank.remote.aio(query, doc_texts),
                timeout=30,  # fail fast on cold start, don't block pipeline
            )

            for i, candidate in enumerate(candidates):
                candidate["rerank_score"] = scores[i]

            candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        except TimeoutError:
            _logger.warning("Re-ranking timed out (cold start?), using distance sort")
            candidates.sort(key=lambda x: x["distance"])
        except Exception as e:
            _logger.warning(f"Re-ranking failed, falling back to distance sort: {e}")
            candidates.sort(key=lambda x: x["distance"])

        return candidates

    async def retrieve_structured(
        self,
        queries: list[str],
        collection_names: list[str] | None = None,
    ) -> list[dict]:
        """
        Multi-query retrieval with cross-encoder re-ranking.

        Returns list of dicts: {table, source, text, distance, rerank_score}
        """
        queries = [q for q in queries if q and q.strip()]
        if not queries:
            return []

        processor = modal.Cls.from_name(APP_NAME, "EmbeddingProcessor")()

        # Embed all queries in one Modal call
        all_vecs = await processor.generate_embeddings.remote.aio(queries)
        if not all_vecs:
            return []

        tables = self._get_tables_to_search(collection_names)
        if not tables:
            return []

        # Over-fetch from each table with each query vector
        all_results = []
        for query_vec in all_vecs:
            results = await self._search_tables(query_vec, tables)
            all_results.extend(results)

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
        reranked = await self._rerank(queries[0], deduped)

        # Keep top N per table type for diversity
        dict_results = []
        text_results = []
        for r in reranked:
            if r["table"] == "latin_dictionary" and len(dict_results) < self.FINAL_LIMIT:
                dict_results.append(r)
            elif len(text_results) < self.FINAL_LIMIT:
                # Every other table counts as "texts" (reference corpora)
                text_results.append(r)

        return dict_results + text_results

    async def retrieve_context(
        self,
        query: str,
        collection_names: list[str] | None = None,
        limit: int = 5,
    ) -> list[str]:
        """Standard interface — single query, returns formatted strings."""
        if not query or not query.strip():
            return []

        try:
            results = await asyncio.wait_for(
                self.retrieve_structured([query], collection_names),
                timeout=self.TIMEOUT_SECONDS,
            )
            return [f"**[Source: {r['source']}]** {r['text']}" for r in results]
        except TimeoutError:
            _logger.error(f"Retrieval timed out after {self.TIMEOUT_SECONDS}s")
            return []
        except Exception as e:
            _logger.error(f"[RAG ERROR] {e}")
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
