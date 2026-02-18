"""
OCR Service implementations.
All services now route to Modal for remote execution on GPU.
"""

import logging

from .interfaces import OCRInterface
from .skip_service import SkipService

logger = logging.getLogger(__name__)


class TrOCRTridisService(OCRInterface):
    async def process_image(self, image_input: bytes) -> list[str]:
        return await super().process_image(image_input)


class TrOCRMedievalService(OCRInterface):
    def __init__(self, variant: str):
        self.variant = variant

    async def process_image(self, image_input: bytes) -> list[str]:
        return await super().process_image(image_input, self.variant)


class QwenService(OCRInterface):
    async def process_image(self, image_input: bytes) -> list[str]:
        return await super().process_image(image_input)


class PaddleService(OCRInterface):
    async def process_image(self, image_input: bytes) -> list[str]:
        return await super().process_image(image_input)


def get_ocr_service(model_id: str, model_variant: str | None = None) -> OCRInterface:
    if model_id == "trocr":
        # Dispatch based on variant
        if model_variant == "trocr-tridis":
            return TrOCRTridisService()
        if model_variant and "medieval" in model_variant:
            return TrOCRMedievalService(variant=model_variant)
        raise ValueError(f"Unsupported TrOCR model variant: {model_variant}")
    if model_id == "qwen2vl-catmus":
        return QwenService()
    if model_id == "paddleocr":
        return PaddleService()
    if model_id == "skip":
        return SkipService()
    raise ValueError(f"Unsupported OCR model: {model_id}")
