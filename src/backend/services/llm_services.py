"""
LLM Service implementations.
"""

import os
from collections.abc import AsyncGenerator

from interfaces import LLMInterface

from .gemini_base import BaseGeminiService

SYSTEM_PROMPT = """\
You are Interpres, an expert in medieval Latin paleography and translation.

You will receive:
- **OCR Text (raw)**: Text extracted directly from a manuscript image via OCR. \
This may contain character-level errors.
- **Corrected Text** (when available): The same text after automated correction. \
This may improve accuracy but can also introduce new errors.
- **Reference Materials** (when available): Relevant passages from Latin dictionaries \
and parallel texts retrieved from a knowledge base.

Your task:
1. **Cross-reference** the raw OCR and corrected versions. Where they disagree, \
use context, grammar, and the reference materials to determine the most likely original text.
2. **Translate** the reconstructed Latin text faithfully.
3. If there are ambiguous or damaged sections, note them briefly.

Output format:
- Start with the translation directly.
- If you have important notes about readings or ambiguities, \
add them after the translation under a "Notes" heading.
- Be concise. Do not explain your reasoning at length unless the user specifically asks."""


class GeminiLLMService(BaseGeminiService, LLMInterface):
    """Google Gemini API using new google-genai SDK."""

    DEFAULT_MODEL = "gemini-2.5-flash"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        super().__init__(api_key)
        self.model = model if model else self.DEFAULT_MODEL

    async def generate_response(self, prompt: str, context: list[str] | None = None) -> str:
        if not self.client:
            return "[Gemini Error] GEMINI_API_KEY/GOOGLE_API_KEY not set"

        try:
            from google.genai import types

            response = self.client.models.generate_content(
                model=self.model,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
                contents=prompt,
            )
            return response.text
        except Exception as e:
            return f"[Gemini Error] {str(e)}"

    async def generate_response_streaming(
        self, prompt: str, context: list[str] | None = None
    ) -> AsyncGenerator[str, None]:
        """Gemini streaming with new SDK."""
        if not self.client:
            yield "[Gemini Error] GEMINI_API_KEY/GOOGLE_API_KEY not set"
            return

        try:
            from google.genai import types

            for chunk in self.client.models.generate_content_stream(
                model=self.model,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
                contents=prompt,
            ):
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            yield f"[Gemini Error] {str(e)}"


class OpenAILLMService(LLMInterface):
    """OpenAI API - supports user-specified model."""

    DEFAULT_MODEL = "gpt-4o-mini"

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model if model else self.DEFAULT_MODEL

    async def generate_response(self, prompt: str, context: list[str] | None = None) -> str:
        if not self.api_key:
            return "[OpenAI Error] OPENAI_API_KEY not set"

        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.api_key)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
            response = client.chat.completions.create(model=self.model, messages=messages)
            return response.choices[0].message.content
        except Exception as e:
            return f"[OpenAI Error] {str(e)}"

    async def generate_response_streaming(
        self, prompt: str, context: list[str] | None = None
    ) -> AsyncGenerator[str, None]:
        """OpenAI streaming with stream=True."""
        if not self.api_key:
            yield "[OpenAI Error] OPENAI_API_KEY not set"
            return

        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.api_key)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
            stream = client.chat.completions.create(model=self.model, messages=messages, stream=True)

            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            yield f"[OpenAI Error] {str(e)}"


def get_llm_service(model_id: str, api_keys: dict | None = None, model_variant: str | None = None) -> LLMInterface:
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
