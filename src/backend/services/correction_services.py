"""
Correction Service implementations.
All ByT5 services route to Modal for remote GPU execution.
"""

import logging

import modal

from interfaces import CorrectionInterface

logger = logging.getLogger(__name__)

# Maps sub-model ID to HuggingFace repo
BYT5_VARIANTS = {
    "byt5-yayamomt": "yayamomt/byt5-medieval-ocr-correction",
    "byt5-wnkh": "wnkh/byt5-ocr-correction-3-Feb",
}


class SkipCorrectionService(CorrectionInterface):
    """Skip correction - pass through text unchanged."""

    async def correct_text(self, lines: list[str]) -> list[str]:
        return lines


class ByT5CorrectionService(CorrectionInterface):
    """ByT5 OCR correction via Modal GPU."""

    APP_NAME = "interpres-backend"
    SERVICE_NAME = "ByT5CorrectionService"

    def __init__(self, variant: str | None = None):
        default_variant = "byt5-wnkh"
        selected_variant = variant or default_variant
        self.repo_id = BYT5_VARIANTS.get(selected_variant, BYT5_VARIANTS[default_variant])

    async def correct_text(self, lines: list[str]) -> list[str]:
        if not lines:
            return []

        try:
            non_empty = [line for line in lines if line.strip()]
            if not non_empty:
                return lines

            logger.info(
                f"Calling Modal ByT5CorrectionService.correct ({self.repo_id}) for {len(non_empty)} non-empty lines..."
            )
            ServiceCls = modal.Cls.from_name(self.APP_NAME, self.SERVICE_NAME)
            service = ServiceCls()
            corrected_batch = await service.correct.remote.aio(non_empty, self.repo_id)

            # Reconstruct full list preserving empty lines
            it = iter(corrected_batch)
            result = [next(it) if line.strip() else line for line in lines]

            logger.info("Modal ByT5 correction completed")
            return result
        except Exception as e:
            logger.error(f"Modal ByT5 correction failed: {e}")
            return [f"[Error] ByT5 correction failed: {str(e)}"]


def get_correction_service(model_id: str, model_variant: str | None = None) -> CorrectionInterface:
    """Factory to get Correction service by model ID."""
    if model_id == "byt5":
        return ByT5CorrectionService(variant=model_variant)
    return SkipCorrectionService()
