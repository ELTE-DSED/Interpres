"""
Base class for Google Gemini services.
Handles API key configuration and common initialization.
"""
import os
from typing import Optional
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

class BaseGeminiService:
    """
    Base class for all Gemini-based services (LLM, Embeddings, OCR).
    Handles authentication and configuration.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Gemini configuration.
        
        Args:
            api_key: Optional API key. If not provided, checks GOOGLE_API_KEY 
                     and GEMINI_API_KEY environment variables.
        """
        self.api_key = api_key or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        
        if not self.api_key:
            # We don't raise error here to allow lazy failure or graceful degradation 
            # (services check self.api_key before making calls)
            print("WARNING: GOOGLE_API_KEY/GEMINI_API_KEY not found. Gemini services will fail.")
        else:
            try:
                genai.configure(api_key=self.api_key)
            except Exception as e:
                print(f"Error configuring Gemini API: {e}")
