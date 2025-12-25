"""
Correction Service implementations.
"""
import httpx
from interfaces import CorrectionInterface


class SkipCorrectionService(CorrectionInterface):
    """Skip correction - pass through text unchanged."""
    async def correct_text(self, text_input: str) -> str:
        return text_input


class LocalCorrectionService(CorrectionInterface):
    """Local ByT5 correction model."""
    def __init__(self, model_path: str = "google/byt5-small"):
        self.model_path = model_path
        self._model = None
        self._tokenizer = None
    
    async def correct_text(self, text_input: str) -> str:
        # Lazy load model
        if self._model is None:
            from transformers import T5ForConditionalGeneration, AutoTokenizer
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_path)
            self._model = T5ForConditionalGeneration.from_pretrained(self.model_path)
        
        return f"[LocalCorrection] {text_input}"


class RemoteCorrectionService(CorrectionInterface):
    """Remote correction via API."""
    def __init__(self, api_url: str = "http://localhost:8002/correct"):
        self.api_url = api_url
    
    async def correct_text(self, text_input: str) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.post(self.api_url, json={"text": text_input})
            if response.status_code == 200:
                return response.json().get("corrected", text_input)
            return f"[RemoteCorrection] Error: {response.status_code}"


def get_correction_service(model_id: str) -> CorrectionInterface:
    """Factory to get Correction service by model ID."""
    services = {
        "skip": SkipCorrectionService,
        "byt5-local": LocalCorrectionService,
        "byt5-api": RemoteCorrectionService,
    }
    return services.get(model_id, SkipCorrectionService)()
