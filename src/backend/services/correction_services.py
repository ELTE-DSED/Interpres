"""
Correction Service implementations.
"""

from interfaces import CorrectionInterface


class SkipCorrectionService(CorrectionInterface):
    """Skip correction - pass through text unchanged."""

    async def correct_text(self, text_input: str) -> str:
        return text_input


def get_correction_service(model_id: str) -> CorrectionInterface:
    """Factory to get Correction service by model ID."""
    return SkipCorrectionService()
