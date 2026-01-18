from abc import ABC, abstractmethod
from typing import Any, List, Optional, AsyncGenerator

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
    async def retrieve_context(self, query: str, collection_names: Optional[List[str]] = None) -> List[str]:
        """Retrieve relevant context for a query from specific collections."""
        pass

class LLMInterface(ABC):
    @abstractmethod
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        """Generate a response based on prompt and optional context."""
        pass
    
    async def generate_response_streaming(self, prompt: str, context: Optional[List[str]] = None) -> AsyncGenerator[str, None]:
        """Generate a response with streaming - yields text chunks as they're generated.
        Default implementation falls back to non-streaming."""
        result = await self.generate_response(prompt, context)
        yield result
