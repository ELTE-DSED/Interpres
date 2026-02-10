"""
RAG Service implementations.
"""

from typing import Any

from interfaces import RAGInterface

_rag_service_instance = None

from typing import Any

class SkipRAGService(RAGInterface):
    """Skip RAG - return empty context."""

    async def retrieve_context(self, query: str, collection_names: list[str] | None = None) -> list[str]:
        return []


class RAGService(RAGInterface):
    """
    RAG Service that uses Modal for remote retrieval (embedding + search).
    No local chromadb dependency required.
    """

    DEFAULT_COLLECTIONS = ["latin_texts", "latin_dictionary"]

    def __init__(self, api_keys: dict[str, str] = None):
        # api_keys might be used if we need to pass them to Modal, but Modal handles secrets mostly.
        pass

    async def retrieve_context(self, query: str, collection_names: list[str] | None = None) -> list[str]:
        if not query or not query.strip():
            return []
        if collection_names is None:
            collection_names = self.DEFAULT_COLLECTIONS
        if not collection_names:
            return []

        # Call Modal class method directly
        import modal

        try:
            EmbeddingProcessor = modal.Cls.from_name("interpres-backend", "EmbeddingProcessor")
            processor = EmbeddingProcessor()
            results = await processor.retrieve_context.remote.aio(query=query, collection_names=collection_names)
            return results
        except Exception as e:
            print(f"Error calling Modal RAG: {e}")
            return []

    async def retrieve_context_from_collections(
        self, query: str, collection_names: list[str], limit_per_collection: int = 3
    ) -> list[dict[str, Any]]:
        # TODO: Implement structured retrieval in Modal if needed for search UI.
        # For now, return empty to prevent errors if search endpoint is called.
        return []

    async def retrieve_context_from_collections(
        self, query: str, collection_names: list[str], limit_per_collection: int = 3
    ) -> list[dict[str, Any]]:
        # TODO: Implement structured retrieval in Modal if needed for search UI.
        # For now, return empty to prevent errors if search endpoint is called.
        return []

def get_rag_service(model_id: str = "chromadb", api_keys: dict[str, str] = None) -> RAGInterface:
    """Factory to get RAG service by model ID."""
    if model_id == "skip":
        return SkipRAGService()
    if model_id == "chromadb":
        return RAGService(api_keys=api_keys)
    return SkipRAGService()


def get_user_collection_names(user_id: str) -> list[str]:
    """
    Get ChromaDB collection names for user's enabled collections.
    Convenience function for pipeline integration.
    """
    from db.collections import get_enabled_collections_for_user

    collections = get_enabled_collections_for_user(user_id)
    return [c["chroma_collection_name"] for c in collections]
