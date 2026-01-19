"""
Base class for Google Gemini services using the new google-genai SDK.
Handles API key configuration and client initialization.
"""
import os
from typing import Optional
from google import genai
from dotenv import load_dotenv

load_dotenv()


class BaseGeminiService:
    """
    Base class for all Gemini-based services (LLM, Embeddings, OCR).
    Provides a shared client instance for the new google-genai SDK.
    """
    
    _client: Optional[genai.Client] = None
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Gemini client.
        
        Args:
            api_key: Optional API key. If not provided, checks GOOGLE_API_KEY 
                     and GEMINI_API_KEY environment variables.
        """
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        
        if not self.api_key:
            print("WARNING: GOOGLE_API_KEY/GEMINI_API_KEY not found. Gemini services will fail.")
            self._client = None
        else:
            try:
                self._client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"Error initializing Gemini Client: {e}")
                self._client = None
    
    @property
    def client(self) -> Optional[genai.Client]:
        """Get the initialized Gemini client."""
        return self._client
