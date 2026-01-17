import os
import time
from typing import List, Optional
from .gemini_base import BaseGeminiService

# Try importing new client
try:
    from google import genai
except ImportError:
    genai = None

import google.generativeai as genai_old

class EmbeddingService(BaseGeminiService):
    def __init__(self, api_key: Optional[str] = None):
        super().__init__(api_key)
        # We can initialize a client here if desired
        if self.api_key and genai:
             self.client = genai.Client(api_key=self.api_key)
        else:
             self.client = None

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a list of documents using Gemini gemini-embedding-001.
        """
        if not texts:
            return []
        
        embeddings = []
        for text in texts:
            try:
                # Use new client if available and key set
                if self.client:
                    result = self.client.models.embed_content(
                        model="gemini-embedding-001",
                        contents=text,
                    )
                    if hasattr(result, 'embeddings'):
                         # New API might return list of embeddings if input is list, 
                         # but here input is single string?
                         # embed_content signature: contents can be str or list[str]
                         # Check return type. Usually result.embeddings[0].values
                         # But let's check attributes safely
                         pass
                    
                    # Based on Vertex AI docs / new SDK:
                    # result.embeddings[0].values
                    if hasattr(result, 'embeddings') and result.embeddings:
                         embeddings.append(result.embeddings[0].values)
                    elif hasattr(result, 'embedding'):
                         embeddings.append(result.embedding)
                    else:
                         embeddings.append([])
                else:
                    # Fallback to configuring global (Not thread safe but fallback)
                    if self.api_key:
                        genai_old.configure(api_key=self.api_key)
                    
                    result = genai_old.embed_content(
                        model="gemini-embedding-001",
                        content=text,
                        task_type="retrieval_document"
                    )
                    embeddings.append(result['embedding'])
                
                time.sleep(0.05) 
            except Exception as e:
                print(f"Error embedding document: {e}")
                if embeddings:
                    embeddings.append([0.0] * len(embeddings[0]))
                else:
                    embeddings.append([]) 

        return embeddings

    def embed_query(self, query: str) -> List[float]:
        """Embed a single query."""
        if not self.api_key:
             raise ValueError("GOOGLE_API_KEY/GEMINI_API_KEY not set")
            
        try:
            if self.client:
                result = self.client.models.embed_content(
                    model="gemini-embedding-001",
                    contents=query,
                )
                if hasattr(result, 'embeddings') and result.embeddings:
                     return result.embeddings[0].values
                elif hasattr(result, 'embedding'):
                     return result.embedding
                return []
            else:
                if self.api_key:
                    genai_old.configure(api_key=self.api_key)
                
                result = genai_old.embed_content(
                    model="gemini-embedding-001",
                    content=query,
                    task_type="retrieval_query"
                )
                return result['embedding']
        except Exception as e:
            print(f"Error embedding query: {e}")
            return []

def get_embedding_service(api_key: Optional[str] = None) -> EmbeddingService:
    """Factory returns new instance to support per-request keys."""
    return EmbeddingService(api_key=api_key)
