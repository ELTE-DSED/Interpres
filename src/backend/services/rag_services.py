"""
RAG Service implementations.
"""
import os
import chromadb
from typing import List, Dict, Any, Optional
from interfaces import RAGInterface
from services.embeddings import get_embedding_service


class PlaceholderRAGService(RAGInterface):
    """Placeholder RAG - returns empty context for now."""
    async def retrieve_context(self, query: str, collection_names: Optional[List[str]] = None) -> List[str]:
        return []
    
    async def retrieve_context_from_collections(
        self, query: str, collection_names: List[str], limit_per_collection: int = 3
    ) -> List[Dict[str, Any]]:
        return []


class ChromaDBRAGService(RAGInterface):
    """
    RAG Service using ChromaDB for vector storage and retrieval.
    Supports dynamic collection selection for multi-tenant RAG.
    """
    
    # Default global collections (backward compatibility)
    DEFAULT_COLLECTIONS = ["latin_texts", "latin_dictionary"]
    
    def __init__(self, persistence_path: str = "./data/chroma_db", api_keys: Dict[str, str] = None):
        self.client = chromadb.PersistentClient(path=persistence_path)
        
        # Pass Gemini key to embedding service if available
        gemini_key = api_keys.get("gemini") if api_keys else None
        self.embedding_service = get_embedding_service(api_key=gemini_key)
    
    async def retrieve_context(
        self, 
        query: str, 
        collection_names: Optional[List[str]] = None
    ) -> List[str]:
        """
        Retrieve relevant context for a query from specified collections.
        
        Args:
            query: The search query
            collection_names: List of ChromaDB collection names to search.
                              If None, uses default global collections.
        
        Returns:
            List of formatted context strings for LLM prompt injection.
        """
        if not query or not query.strip():
            return []
        
        # Use default collections if none specified
        if collection_names is None:
            collection_names = self.DEFAULT_COLLECTIONS
        
        if not collection_names:
            return []  # Explicit empty means no RAG context
        
        import asyncio

        # Embed the query (blocking, so offload to thread)
        query_embedding = await asyncio.to_thread(self.embedding_service.embed_query, query)
        
        all_results = []

        # Query each collection
        for col_name in collection_names:
            try:
                collection = self.client.get_collection(col_name)
                # Query for top 3 results per collection (blocking)
                results = await asyncio.to_thread(
                    collection.query,
                    query_embeddings=[query_embedding],
                    n_results=3,
                    include=["documents", "metadatas", "distances"]
                )
                
                # Format results
                if results and results['documents']:
                    docs = results['documents'][0]
                    metadatas = results['metadatas'][0]
                    distances = results['distances'][0]
                    
                    for i, doc in enumerate(docs):
                        source = metadatas[i].get("source", "Unknown") if metadatas[i] else "Unknown"
                        
                        if col_name == "latin_dictionary":
                            formatted = f"**[Dictionary]** {doc}" 
                        else:
                            formatted = f"**[Source: {source}]** {doc}"
                        
                        all_results.append(formatted)
                        
            except ValueError:
                # Collection might not exist yet
                continue
            except Exception as e:
                print(f"Error querying collection {col_name}: {e}")
                continue

        return all_results
    
    async def retrieve_context_from_collections(
        self,
        query: str,
        collection_names: List[str],
        limit_per_collection: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Search across specified collections and return structured results.
        
        Used by the /collections/search endpoint for the Knowledge Base feature.
        
        Args:
            query: The search query
            collection_names: List of ChromaDB collection names to search
            limit_per_collection: Maximum results per collection
        
        Returns:
            List of dicts with content, source, collection, and distance.
        """
        if not query or not query.strip():
            return []
        
        if not collection_names:
            return []
        
        import asyncio

        # Embed the query
        query_embedding = await asyncio.to_thread(self.embedding_service.embed_query, query)
        
        all_results = []

        for col_name in collection_names:
            try:
                collection = self.client.get_collection(col_name)
                results = await asyncio.to_thread(
                    collection.query,
                    query_embeddings=[query_embedding],
                    n_results=limit_per_collection,
                    include=["documents", "metadatas", "distances"]
                )
                
                if results and results['documents']:
                    docs = results['documents'][0]
                    metadatas = results['metadatas'][0]
                    distances = results['distances'][0]
                    
                    for i, doc in enumerate(docs):
                        source = metadatas[i].get("source", "Unknown") if metadatas[i] else "Unknown"
                        
                        all_results.append({
                            "content": doc,
                            "source": source,
                            "collection": col_name,
                            "distance": distances[i] if distances else 0.0
                        })
                        
            except ValueError:
                continue
            except Exception as e:
                print(f"Error querying collection {col_name}: {e}")
                continue

        # Sort by distance (lower is better for L2/cosine)
        all_results.sort(key=lambda x: x["distance"])
        
        return all_results


_rag_service_instance = None


def get_rag_service(model_id: str = "chromadb", api_keys: Dict[str, str] = None) -> RAGInterface:
    """Factory to get RAG service by model ID."""
    global _rag_service_instance
    
    if model_id == "chromadb":
        # Always return new instance to ensure correct API key is used
        os.makedirs("./data/chroma_db", exist_ok=True)
        return ChromaDBRAGService(api_keys=api_keys)
    
    return PlaceholderRAGService()


def get_user_collection_names(user_id: str) -> List[str]:
    """
    Get ChromaDB collection names for user's enabled collections.
    Convenience function for pipeline integration.
    """
    from db.collections import get_enabled_collections_for_user
    collections = get_enabled_collections_for_user(user_id)
    return [c["chroma_collection_name"] for c in collections]

