import os
from typing import List, Union
import numpy as np
from FlagEmbedding import BGEM3FlagModel

from device import get_device_str

class EmbeddingService:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EmbeddingService, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if self._model is None:
            # Load BGE-M3 model
            # use_fp16=True for faster inference and lower memory usage if supported
            print("Loading BGE-M3 embedding model...")
            self._model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True, device=get_device_str())
            print("BGE-M3 model loaded.")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a list of documents. 
        BGE-M3 returns a dictionary with 'dense_vecs', 'lexical_weights', etc.
        We primarily use 'dense_vecs' for standard dense retrieval in ChromaDB.
        """
        if not texts:
            return []
        
        embeddings = self._model.encode(texts, return_dense=True, return_sparse=False, return_colbert_vecs=False)
        # embeddings['dense_vecs'] is a numpy array, convert to list
        return embeddings['dense_vecs'].tolist()

    def embed_query(self, query: str) -> List[float]:
        """Embed a single query."""
        embeddings = self._model.encode([query], return_dense=True, return_sparse=False, return_colbert_vecs=False)
        return embeddings['dense_vecs'][0].tolist()

# Global instance
_embedding_service = None

def get_embedding_service() -> EmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
