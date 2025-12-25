"""
LLM Service implementations.
"""
import os
import httpx
from typing import List, Optional
from interfaces import LLMInterface


class GeminiLLMService(LLMInterface):
    """Google Gemini API - supports user-specified model."""
    
    DEFAULT_MODEL = "gemini-2.0-flash"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self.model = model if model else self.DEFAULT_MODEL
    
    async def generate_response(self, prompt: str, context: Optional[List[str]] = None) -> str:
        if not self.api_key:
            return "[Gemini Error] GEMINI_API_KEY not set"
        
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(self.model)
            
            full_prompt = prompt
            if context:
                full_prompt = f"Context:\n{chr(10).join(context)}\n\n{prompt}"
            
            response = model.generate_content(full_prompt)
            return response.text
        except Exception as e:
            return f"[Gemini Error] {str(e)}"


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

