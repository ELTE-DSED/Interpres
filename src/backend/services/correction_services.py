"""
Correction Service implementations.
All ByT5 services route to Modal for remote GPU execution.
"""

import logging

from .interfaces import CorrectionInterface
from .skip_service import SkipService

logger = logging.getLogger(__name__)

# Maps sub-model ID to HuggingFace repo
BYT5_VARIANTS = {
    "byt5-yayamomt": "yayamomt/byt5-medieval-ocr-correction",
    "byt5-wnkh": "wnkh/interpres-ocr-correction",
}


class CorrectionService(CorrectionInterface):
    def __init__(self, variant: str):
        if variant not in BYT5_VARIANTS:
            raise ValueError(f"Invalid ByT5 variant: '{variant}'. Available: {list(BYT5_VARIANTS.keys())}")
        self.repo_id = BYT5_VARIANTS[variant]

    async def correct_text(self, lines: list[str]) -> list[str]:
        return await super().correct_text(lines)


def get_correction_service(model_id: str, model_variant: str | None = None) -> CorrectionInterface:
    """Factory to get Correction service by model ID."""
    if model_id == "byt5":
        return CorrectionService(variant=model_variant)
    return SkipService()
