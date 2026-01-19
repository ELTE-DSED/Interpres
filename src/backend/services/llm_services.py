"""
LLM Service implementations.
"""
import os
import httpx
import json
from typing import List, Optional, AsyncGenerator
from interfaces import LLMInterface


from .gemini_base import BaseGeminiService

class GeminiLLMService(BaseGeminiService, LLMInterface):
    """Google Gemini API using new google-genai SDK."""
    
    DEFAULT_MODEL = "gemini-2.5-flash"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        super().__init__(api_key)
        self.model = model if model else self.DEFAULT_MODEL
    
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        if not self.client:
            return "[Gemini Error] GEMINI_API_KEY/GOOGLE_API_KEY not set"
        
        try:
            full_prompt = prompt
            if context:
                full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
            
            # New SDK uses client.models.generate_content
            response = self.client.models.generate_content(
                model=self.model,
                contents=full_prompt
            )
            return response.text
        except Exception as e:
            return f"[Gemini Error] {str(e)}"
    
    async def generate_response_streaming(self, prompt: str, context: Optional[List[str]] = None) -> AsyncGenerator[str, None]:
        """Gemini streaming with new SDK."""
        if not self.client:
            yield "[Gemini Error] GEMINI_API_KEY/GOOGLE_API_KEY not set"
            return
        
        try:
            full_prompt = prompt
            if context:
                full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
            
            # New SDK streaming
            for chunk in self.client.models.generate_content_stream(
                model=self.model,
                contents=full_prompt
            ):
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            yield f"[Gemini Error] {str(e)}"


class OpenAILLMService(LLMInterface):
    """OpenAI API - supports user-specified model."""
    
    DEFAULT_MODEL = "gpt-4o-mini"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model if model else self.DEFAULT_MODEL
    
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        if not self.api_key:
            return "[OpenAI Error] OPENAI_API_KEY not set"
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key)
            
            messages = []
            if context:
                messages.append({"role": "system", "content": f"Context:\n{chr(10).join(context)}"})
            messages.append({"role": "user", "content": prompt})
            
            response = client.chat.completions.create(
                model=self.model,
                messages=messages
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"[OpenAI Error] {str(e)}"
    
    async def generate_response_streaming(self, prompt: str, context: Optional[List[str]] = None) -> AsyncGenerator[str, None]:
        """OpenAI streaming with stream=True."""
        if not self.api_key:
            yield "[OpenAI Error] OPENAI_API_KEY not set"
            return
        
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key)
            
            messages = []
            if context:
                messages.append({"role": "system", "content": f"Context:\n{chr(10).join(context)}"})
            messages.append({"role": "user", "content": prompt})
            
            stream = client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            yield f"[OpenAI Error] {str(e)}"





def get_llm_service(model_id: str, api_keys: Optional[dict] = None, model_variant: Optional[str] = None) -> LLMInterface:
    """Factory to get LLM service by model ID with optional user API keys and model variant."""
    api_keys = api_keys or {}
    
    if model_id == "gemini":
        return GeminiLLMService(api_key=api_keys.get("gemini"), model=model_variant)
    elif model_id == "openai":
        return OpenAILLMService(api_key=api_keys.get("openai"), model=model_variant)
    elif model_id == "local-llm":
        raise ValueError("Local LLM not supported")
    else:
        # Default to Gemini if available
        if api_keys.get("gemini"):
            return GeminiLLMService(api_key=api_keys.get("gemini"), model=model_variant)
        raise ValueError("No valid LLM service found")

