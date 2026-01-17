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
    async def retrieve_context(self, query: str) -> List[str]:
        # TODO: Implement actual RAG retrieval
        return []

class ChromaDBRAGService(RAGInterface):
    """
    RAG Service using ChromaDB for vector storage and retrieval.
    """
    def __init__(self, persistence_path: str = "./data/chroma_db", api_keys: Dict[str, str] = None):
        self.client = chromadb.PersistentClient(path=persistence_path)
        
        # Pass Gemini key to embedding service if available
        # We assume 'gemini' key is used for embeddings if we are using Gemini embeddings
        gemini_key = api_keys.get("gemini") if api_keys else None
        self.embedding_service = get_embedding_service(api_key=gemini_key)
        
        # Collections we expect to query
        # TODO: Query collections from user's POV (e.g. global collections from us, user-specific collections from their own)
        self.collection_names = ["latin_texts", "latin_dictionary"]

    async def retrieve_context(self, query: str) -> List[str]:
        # ... existing implementation ... (unchanged logic, just context)
        """
        Retrieve relevant context for a query from all available collections.
        """
        if not query or not query.strip():
            return []

        import asyncio

        # Embed the query (blocking, so offload to thread)
        query_embedding = await asyncio.to_thread(self.embedding_service.embed_query, query)
        
        all_results = []

        # Query each collection
        for col_name in self.collection_names:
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
                        # Filter by distance if needed (lower is better for L2, higher for cosine similarity depending on implementation)
                        # Chroma default is L2. 
                        # Simple thresholding could be added here.
                        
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

_rag_service_instance = None

def get_rag_service(model_id: str = "chromadb", api_keys: Dict[str, str] = None) -> RAGInterface:
    """Factory to get RAG service by model ID."""
    global _rag_service_instance
    
    # If keys are provided, we might need a fresh instance or update the existing one
    # For simplicity in this refactor, if keys are present, we return a new instance 
    # OR we rely on the singleton logic but Update the singleton?
    # Updating singleton is risky for concurrency.
    # Creating new instance per request is safer for keys.
    # ChromaDB PersistentClient expects to be reused? It handles file locks.
    # Let's instantiate per request if api_keys provided, otherwise use singleton fallback.
    
    if model_id == "chromadb":
        # Always return new instance to ensure correct API key is used
        # (ChromaClient internal logic handles connection pooling/locks usually)
        os.makedirs("./data/chroma_db", exist_ok=True)
        return ChromaDBRAGService(api_keys=api_keys)
    
    return PlaceholderRAGService()
