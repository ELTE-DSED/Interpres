"""
LLM Service implementations.
"""

import logging
import os
from collections.abc import AsyncGenerator

from google import genai
from google.genai import types
from openai import OpenAI
from pydantic import BaseModel

from .interfaces import LLMInterface

_logger = logging.getLogger(__name__)


def _clean_api_error(e: Exception) -> str:
    """Extract a human-readable error message from API exceptions."""
    msg = str(e)
    # Gemini errors contain a nested dict with 'message' key
    if "'message':" in msg:
        import re

        match = re.search(r"'message':\s*'([^']+)'", msg)
        if match:
            return match.group(1)
    return msg.split("\n")[0][:200]  # First line, capped


SYSTEM_PROMPT = """\
You are Interpres, an expert in medieval Latin paleography and translation.

You will receive:
- **OCR Text (raw)** (when available): Text extracted directly from a manuscript image via OCR. \
This may contain character-level errors.
- **Suggested Corrected Text** (when available): The same text after automated correction by a ByT5 model. \
This may improve accuracy but can also introduce new errors. \
Especially if the text is too long or the OCR already contains some error.
- **Dictionary Matches** (when available): Relevant entries from Latin dictionaries (high reliability).
- **Parallel Text Matches** (when available): Similar passages from Latin-English parallel corpora (reference only).

Your task:
1. **Cross-reference** the raw OCR and suggested corrected versions. Where they disagree, \
use context, grammar, and the reference materials to determine the most likely original text.
2. **Translate** the reconstructed Latin text faithfully.
3. If there are ambiguous or damaged sections, note them briefly.

You MUST respond with a JSON object containing exactly two keys:
- "translation": The English translation of the Latin text.
- "note": Brief notes about ambiguous readings, damaged sections, or translation choices. \
Use an empty string if there are no notes."""


class TranslationResponse(BaseModel):
    translation: str
    note: str


# Gemini JSON config
GEMINI_JSON_CONFIG = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    response_mime_type="application/json",
    response_schema=TranslationResponse,
)


class GeminiService(LLMInterface):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key
        self.model = model
        self._client: genai.Client | None = None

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

    async def generate(self, prompt: str, image_input: bytes | None = None) -> AsyncGenerator[str, None]:
        if not self.client:
            yield "[ERROR] GEMINI_API_KEY/GOOGLE_API_KEY not set"
            return

        try:
            contents = [prompt]
            if image_input:
                contents.append(types.Part.from_bytes(data=image_input, mime_type="image/jpeg"))

            for chunk in self.client.models.generate_content_stream(
                model=self.model,
                config=GEMINI_JSON_CONFIG,
                contents=contents,
            ):
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            yield f"[ERROR] {_clean_api_error(e)}"


class GPTService(LLMInterface):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model
        self._client: OpenAI | None = None

        if self.api_key:
            try:
                self._client = OpenAI(api_key=self.api_key)
            except Exception as e:
                _logger.error(f"Error initializing OpenAI Client: {e}")

    async def generate(self, prompt: str, image_input: bytes | None = None) -> AsyncGenerator[str, None]:
        if not self._client:
            yield "[ERROR] OPENAI_API_KEY not set"
            return

        try:
            client = self._client

            content_list = [{"type": "text", "text": prompt}]

            if image_input:
                import base64

                base64_image = base64.b64encode(image_input).decode("utf-8")
                content_list.append(
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}}
                )

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT + "\n\nRespond with valid JSON only."},
                {"role": "user", "content": content_list},
            ]
            stream = client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                stream=True,
            )
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            yield f"[ERROR] {_clean_api_error(e)}"


def get_llm_service(model_id: str, api_keys: dict | None = None, model_variant: str | None = None) -> LLMInterface:
    """Factory to get LLM service by model ID with optional user API keys and model variant."""
    api_keys = api_keys or {}

    if model_id == "gemini":
        return GeminiService(api_key=api_keys.get("gemini"), model=model_variant)
    elif model_id == "openai":
        return GPTService(api_key=api_keys.get("openai"), model=model_variant)
    else:
        raise ValueError(f"Unknown LLM model: {model_id}")
