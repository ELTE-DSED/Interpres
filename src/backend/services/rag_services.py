"""
RAG Service implementations.
"""
import os
from typing import List, Dict, Any, Optional
from interfaces import RAGInterface







_rag_service_instance = None



class HybridRAGService(RAGInterface):
    """
    RAG Service that uses Modal for remote retrieval (embedding + search).
    No local chromadb dependency required.
    """
    DEFAULT_COLLECTIONS = ["latin_texts", "latin_dictionary"]

    def __init__(self, persistence_path: str = "./data/chroma_db", api_keys: Dict[str, str] = None):
        # persistence_path is ignored as we use Modal Volume
        # api_keys might be used if we need to pass them to Modal, but Modal handles secrets mostly.
        pass
        
    async def retrieve_context(
        self, 
        query: str, 
        collection_names: Optional[List[str]] = None
    ) -> List[str]:
        if not query or not query.strip(): return []
        if collection_names is None: collection_names = self.DEFAULT_COLLECTIONS
        if not collection_names: return []
        
        # Call Modal class method directly
        import modal
        try:
            EmbeddingProcessor = modal.Cls.from_name("interpres-backend", "EmbeddingProcessor")
            processor = EmbeddingProcessor()
            results = await processor.retrieve_context.remote.aio(
                query=query, 
                collection_names=collection_names
            )
            return results
        except Exception as e:
            print(f"Error calling Modal RAG: {e}")
            return []

    async def retrieve_context_from_collections(
        self,
        query: str,
        collection_names: List[str],
        limit_per_collection: int = 3
    ) -> List[Dict[str, Any]]:
        # TODO: Implement structured retrieval in Modal if needed for search UI.
        # For now, return empty to prevent errors if search endpoint is called.
        return []


def get_rag_service(model_id: str = "chromadb", api_keys: Dict[str, str] = None) -> RAGInterface:
    """Factory to get RAG service by model ID."""
    global _rag_service_instance
    
    if model_id == "chromadb":
        os.makedirs("./data/chroma_db", exist_ok=True)
        # Use Hybrid service if we are in "hybrid" mode?
        # For now, since user wants "Everything in local must be GPU-free",
        # we ALWAYS use HybridRAGService for 'chromadb' model because it uses Modal for embedding.
        # Unless we want to support Gemini Embedding API locally?
        # User said "We only expose RAG to Modal" (implying remote embedding).
        # So using HybridRAGService is the correct default for "chromadb" now.
        return HybridRAGService(api_keys=api_keys)
    
    raise ValueError(f"RAG model '{model_id}' not supported")


def get_user_collection_names(user_id: str) -> List[str]:
    """
    Get ChromaDB collection names for user's enabled collections.
    Convenience function for pipeline integration.
    """
    from db.collections import get_enabled_collections_for_user
    collections = get_enabled_collections_for_user(user_id)
    return [c["chroma_collection_name"] for c in collections]

