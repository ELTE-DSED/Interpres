from abc import ABC, abstractmethod
from typing import Any, List, Optional

class OCRInterface(ABC):
    @abstractmethod
    async def process_image(self, image_input: Any) -> str:
        """Process an image and return the recognized text."""
        pass

class CorrectionInterface(ABC):
    @abstractmethod
    async def correct_text(self, text_input: str) -> str:
        """Correct the input text."""
        pass

class RAGInterface(ABC):
    @abstractmethod
    async def retrieve_context(self, query: str) -> List[str]:
        """Retrieve relevant context for a query."""
        pass

class LLMInterface(ABC):
    @abstractmethod
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        """Generate a response based on prompt and optional context."""
        pass
