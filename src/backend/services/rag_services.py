"""
RAG Service implementations.
"""
from typing import List
from interfaces import RAGInterface


class PlaceholderRAGService(RAGInterface):
    """Placeholder RAG - returns empty context for now."""
    async def retrieve_context(self, query: str) -> List[str]:
        # TODO: Implement actual RAG retrieval
        return []


def get_rag_service(model_id: str = "placeholder") -> RAGInterface:
    """Factory to get RAG service by model ID."""
    return PlaceholderRAGService()
