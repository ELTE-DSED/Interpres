"""
RAG Service implementations.
"""
import os
import chromadb
from typing import List, Dict, Any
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
    def __init__(self, persistence_path: str = "./data/chroma_db"):
        self.client = chromadb.PersistentClient(path=persistence_path)
        self.embedding_service = get_embedding_service()
        
        # Collections we expect to query
        self.collection_names = ["latin_texts", "latin_dictionary"]

    async def retrieve_context(self, query: str) -> List[str]:
        """
        Retrieve relevant context for a query from all available collections.
        """
        if not query or not query.strip():
            return []

        # Embed the query
        query_embedding = self.embedding_service.embed_query(query)
        
        all_results = []

        # Query each collection
        for col_name in self.collection_names:
            try:
                collection = self.client.get_collection(col_name)
                # Query for top 3 results per collection
                results = collection.query(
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

def get_rag_service(model_id: str = "chromadb") -> RAGInterface:
    """Factory to get RAG service by model ID."""
    global _rag_service_instance
    
    if model_id == "chromadb":
        if _rag_service_instance is None:
            # Ensure data directory exists
            os.makedirs("./data/chroma_db", exist_ok=True)
            _rag_service_instance = ChromaDBRAGService()
        return _rag_service_instance
    
    return PlaceholderRAGService()
