import os
import time
from typing import List, Optional
from google import genai
from .gemini_base import BaseGeminiService


class EmbeddingService(BaseGeminiService):
    """Embedding service using new google-genai SDK."""
    
    def __init__(self, api_key: Optional[str] = None, model_name: str = "models/gemini-embedding-001"):
        super().__init__(api_key)
        self.model_name = model_name

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a list of documents using the configured Gemini model.
        """
        if not texts:
            return []
        
        if not self.client:
            raise ValueError("GOOGLE_API_KEY/GEMINI_API_KEY not set")
        
        embeddings = []
        for text in texts:
            try:
                result = self.client.models.embed_content(
                    model=self.model_name,
                    contents=text,
                )
                
                if hasattr(result, 'embeddings') and result.embeddings:
                    embeddings.append(result.embeddings[0].values)
                elif hasattr(result, 'embedding'):
                    embeddings.append(result.embedding)
                else:
                    embeddings.append([])
                
                time.sleep(0.05)  # Rate limiting
            except Exception as e:
                print(f"Error embedding document: {e}")
                if embeddings:
                    embeddings.append([0.0] * len(embeddings[0]))
                else:
                    embeddings.append([]) 

        return embeddings

    def embed_query(self, query: str) -> List[float]:
        """Embed a single query."""
        if not self.client:
            raise ValueError("GOOGLE_API_KEY/GEMINI_API_KEY not set")
            
        try:
            result = self.client.models.embed_content(
                model=self.model_name,
                contents=query,
            )
            if hasattr(result, 'embeddings') and result.embeddings:
                return result.embeddings[0].values
            elif hasattr(result, 'embedding'):
                return result.embedding
            return []
        except Exception as e:
            print(f"Error embedding query: {e}")
            return []


def get_embedding_service(api_key: Optional[str] = None, model_name: str = "models/gemini-embedding-001") -> EmbeddingService:
    """Factory returns new instance to support per-request keys and models."""
    return EmbeddingService(api_key=api_key, model_name=model_name)
