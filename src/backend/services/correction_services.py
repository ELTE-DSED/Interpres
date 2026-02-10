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
        self.repo_id = BYT5_VARIANTS.get(variant or "byt5-wnkh", BYT5_VARIANTS["byt5-wnkh"])

    async def correct_text(self, lines: list[str]) -> list[str]:
        if not lines:
            return []

        try:
            logger.info(f"Calling Modal ByT5CorrectionService.correct ({self.repo_id}) for {len(lines)} lines...")
            ServiceCls = modal.Cls.from_name(self.APP_NAME, self.SERVICE_NAME)
            service = ServiceCls()

            corrected = []
            for line in lines:
                if not line.strip():
                    corrected.append(line)
                    continue
                result = await service.correct.remote.aio(line, self.repo_id)
                corrected.append(result)

            logger.info("Modal ByT5 correction completed")
            return corrected
        except Exception as e:
            logger.error(f"Modal ByT5 correction failed: {e}")
            return [f"[Error] ByT5 correction failed: {str(e)}"]


def get_correction_service(model_id: str, model_variant: str | None = None) -> CorrectionInterface:
    """Factory to get Correction service by model ID."""
    if model_id == "byt5":
        return ByT5CorrectionService(variant=model_variant)
    return SkipCorrectionService()
