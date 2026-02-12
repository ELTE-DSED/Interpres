"""
Base class for Google Gemini services using the new google-genai SDK.
Handles API key configuration and client initialization.
"""

import os
import logging
from google import genai

_logger = logging.getLogger(__name__)

class BaseGeminiService:
    """
    Base class for all Gemini-based services (LLM, Embeddings, OCR).
    Provides a shared client instance for the new google-genai SDK.
    """

    _client: genai.Client | None = None

    def __init__(self, api_key: str):
        """
        Initialize Gemini client.

        Args:
            api_key: Optional API key. If not provided, checks GOOGLE_API_KEY
                     and GEMINI_API_KEY environment variables.
        """
        self.api_key = api_key

        if not self.api_key:
            _logger.warning("WARNING: GOOGLE_API_KEY/GEMINI_API_KEY not found. Gemini services will fail.")
            self._client = None
        else:
            try:
                self._client = genai.Client(api_key=self.api_key)
            except Exception as e:
                _logger.error(f"Error initializing Gemini Client: {e}")
                self._client = None

    @property
    def client(self) -> genai.Client | None:
        """Get the initialized Gemini client."""
        return self._client
