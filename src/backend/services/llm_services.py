"""
LLM Service implementations.
"""
import os
import httpx
import json
import google.generativeai as genai
from typing import List, Optional, AsyncGenerator
from interfaces import LLMInterface


from .gemini_base import BaseGeminiService

class GeminiLLMService(BaseGeminiService, LLMInterface):
    """Google Gemini API - supports user-specified model."""
    
    DEFAULT_MODEL = "gemini-2.5-flash"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        super().__init__(api_key)
        self.model = model if model else self.DEFAULT_MODEL
    
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        if not self.api_key:
            return "[Gemini Error] GEMINI_API_KEY/GOOGLE_API_KEY not set"
        
        try:
            # client configuration is handled in base, but genai library uses global config
            # or we can use the client object pattern if we want.
            # Using the generative model directly:
            model = genai.GenerativeModel(self.model)
            
            full_prompt = prompt
            if context:
                full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
            
            response = await model.generate_content_async(full_prompt)
            return response.text
        except Exception as e:
            return f"[Gemini Error] {str(e)}"
    
    async def generate_response_streaming(self, prompt: str, context: Optional[List[str]] = None) -> AsyncGenerator[str, None]:
        """Gemini streaming."""
        if not self.api_key:
            yield "[Gemini Error] GEMINI_API_KEY/GOOGLE_API_KEY not set"
            return
        
        try:
            model = genai.GenerativeModel(self.model)
            
            full_prompt = prompt
            if context:
                full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
            
            # Use streaming version
            async for chunk in await model.generate_content_async(full_prompt, stream=True):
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


class LocalLLMService(LLMInterface):
    """Local LLM via Ollama or similar."""
    def __init__(self, api_url: str = "http://localhost:11434/api/generate", model: str = "llama2"):
        self.api_url = api_url
        self.model = model
    
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        full_prompt = prompt
        if context:
            full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
        
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    self.api_url,
                    json={"model": self.model, "prompt": full_prompt, "stream": False}
                )
                if response.status_code == 200:
                    return response.json().get("response", "")
                return f"[LocalLLM Error] {response.status_code}"
        except httpx.ConnectError:
            return "[LocalLLM Error] Cannot connect to Ollama. Please start Ollama with 'ollama serve' or select a different LLM model (Gemini/OpenAI)."
        except Exception as e:
            return f"[LocalLLM Error] {str(e)}"
    
    async def generate_response_streaming(self, prompt: str, context: Optional[List[str]] = None) -> AsyncGenerator[str, None]:
        """Ollama streaming with stream=True - yields text as it's generated."""
        full_prompt = prompt
        if context:
            full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
        
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                async with client.stream(
                    "POST",
                    self.api_url,
                    json={"model": self.model, "prompt": full_prompt, "stream": True}
                ) as response:
                    if response.status_code != 200:
                        yield f"[LocalLLM Error] {response.status_code}"
                        return
                    
                    async for line in response.aiter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                if "response" in data:
                                    yield data["response"]
                            except json.JSONDecodeError:
                                pass
        except httpx.ConnectError:
            yield "[LocalLLM Error] Cannot connect to Ollama. Please start Ollama with 'ollama serve' or select a different LLM model (Gemini/OpenAI)."
        except Exception as e:
            yield f"[LocalLLM Error] {str(e)}"


class SkipLLMService(LLMInterface):
    """Skip translation - just return the corrected text."""
    
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        # Extract the transcribed text from the prompt and return it as-is
        return "(Skipped)"


def get_llm_service(model_id: str, api_keys: Optional[dict] = None, model_variant: Optional[str] = None) -> LLMInterface:
    """Factory to get LLM service by model ID with optional user API keys and model variant."""
    api_keys = api_keys or {}
    
    if model_id == "skip":
        return SkipLLMService()
    elif model_id == "gemini":
        return GeminiLLMService(api_key=api_keys.get("gemini"), model=model_variant)
    elif model_id == "openai":
        return OpenAILLMService(api_key=api_keys.get("openai"), model=model_variant)
    elif model_id == "local-llm":
        return LocalLLMService()
    else:
        # Default to Gemini if available, otherwise local
        if api_keys.get("gemini"):
            return GeminiLLMService(api_key=api_keys.get("gemini"), model=model_variant)
        return LocalLLMService()

