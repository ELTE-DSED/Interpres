"""
OCR Service implementations.
All services now route to Modal for remote execution on GPU.
"""
import io
import logging
from typing import Any, Optional
from PIL import Image
from interfaces import OCRInterface
import modal

logger = logging.getLogger(__name__)

async def _invoke_modal(service_name: str, method_name: str, image_input: Any, app_name: str = "interpres-backend") -> str:
    """Helper to invoke a method on a Modal class."""
    if isinstance(image_input, bytes):
        image_bytes = image_input
    elif isinstance(image_input, Image.Image):
        buffer = io.BytesIO()
        image_input.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()
    elif isinstance(image_input, str):
        with open(image_input, "rb") as f:
            image_bytes = f.read()
    else:
        return f"[Error] Invalid image input type: {type(image_input)}"

    try:
        logger.info(f"Calling Modal service {service_name}.{method_name}...")
        ServiceCls = modal.Cls.from_name(app_name, service_name)
        service = ServiceCls()
        
        # Get the method dynamically
        method = getattr(service, method_name)
        
        # Call remote method
        result = await method.remote.aio(image_bytes)
        logger.info(f"Modal {service_name} completed successfully")
        return result
    except Exception as e:
        logger.error(f"Modal call failed: {e}")
        return f"[Error] Modal execution failed: {str(e)}"

class TrOCRTridisService(OCRInterface):
    """TrOCR Tridis v2 via Modal."""
    async def process_image(self, image_input: Any) -> str:
        return await _invoke_modal("TrOCRTridisService", "ocr", image_input)

class TrOCRMedievalService(OCRInterface):
    """TrOCR Medieval via Modal."""
    def __init__(self, variant: Optional[str] = None):
        self.variant = variant # Currently only 'base' is supported on Modal side
        
    async def process_image(self, image_input: Any) -> str:
        return await _invoke_modal("TrOCRMedievalService", "ocr", image_input)

class Qwen2VLCATMuSService(OCRInterface):
    """Qwen2-VL CATMuS via Modal."""
    async def process_image(self, image_input: Any) -> str:
        return await _invoke_modal("Qwen2VLService", "ocr", image_input)

class ModalPaddleOCRService(OCRInterface):
    """PaddleOCR via Modal."""
    async def process_image(self, image_input: Any) -> str:
        return await _invoke_modal("OCRService", "ocr", image_input)

# Keep API-based services local as they are just HTTP calls
from .gemini_base import BaseGeminiService

class GeminiService(BaseGeminiService, OCRInterface):
    """Google Gemini API for OCR."""
    DEFAULT_MODEL = "gemini-2.0-flash"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        super().__init__(api_key)
        self.model = model if model else self.DEFAULT_MODEL
    
    async def process_image(self, image_input: Any) -> str:
        if not self.client:
            return "[Gemini] GEMINI_API_KEY/GOOGLE_API_KEY not set."
        try:
            from PIL import Image
            # Convert bytes to PIL Image
            if isinstance(image_input, bytes):
                image = Image.open(io.BytesIO(image_input))
            elif isinstance(image_input, Image.Image):
                image = image_input
            else:
                return "[Gemini] Invalid image input"
            
            prompt = "Please transcribe all the text visible in this image. Output only the transcription, nothing else."
            response = self.client.models.generate_content(
                model=self.model,
                contents=[prompt, image]
            )
            return response.text
        except Exception as e:
            return f"[Gemini Error] {str(e)}"

class GPTService(OCRInterface):
    """OpenAI GPT API for OCR."""
    DEFAULT_MODEL = "gpt-4o-mini"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        import os
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model if model else self.DEFAULT_MODEL
    
    async def process_image(self, image_input: Any) -> str:
        if not self.api_key:
            return "[GPT] OPENAI_API_KEY not set."
        try:
            from openai import OpenAI
            import base64
            client = OpenAI(api_key=self.api_key)
            
            if isinstance(image_input, bytes):
                image_data = base64.b64encode(image_input).decode('utf-8')
            elif isinstance(image_input, Image.Image):
                buffer = io.BytesIO()
                image_input.save(buffer, format="PNG")
                image_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
            else:
                return "[GPT] Invalid image input"
            
            response = client.chat.completions.create(
                model=self.model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Please transcribe all the text visible in this image. Output only the transcription, nothing else."},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}}
                    ]
                }],
                max_tokens=1000
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"[GPT Error] {str(e)}"

def get_ocr_service(model_id: str, api_keys: Optional[dict] = None, model_variant: Optional[str] = None) -> OCRInterface:
    """Factory to get OCR service."""
    api_keys = api_keys or {}
    
    if model_id == "trocr":
        # Dispatch based on variant
        if model_variant == "trocr-tridis":
            return TrOCRTridisService()
        elif model_variant and "medieval" in model_variant:
             # Map variant to model name if needed, or pass as is
             return TrOCRMedievalService(variant=model_variant)
        else:
            # Default fallback
            return TrOCRTridisService()
            

    elif model_id == "qwen2vl-catmus":
        return Qwen2VLCATMuSService()
    elif model_id in ["paddleocr", "local-paddleocr"]:
        return ModalPaddleOCRService()
    elif model_id == "gemini":
        return GeminiService(api_key=api_keys.get("gemini"), model=model_variant)
    elif model_id == "gpt":
        return GPTService(api_key=api_keys.get("openai"), model=model_variant)
    else:
        return ModalPaddleOCRService()
