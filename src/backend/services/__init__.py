"""
Services module - exports all service classes and factory functions.
"""

from .correction_services import (
    ByT5CorrectionService,
    SkipCorrectionService,
    get_correction_service,
)
from .llm_services import (
    GeminiLLMService,
    OpenAILLMService,
    get_llm_service,
)
from .ocr_services import (
    GeminiService,
    GPTService,
    ModalPaddleOCRService,
    Qwen2VLCATMuSService,
    TrOCRMedievalService,
    TrOCRTridisService,
    get_ocr_service,
)
from .rag_services import (
    RAGService,
    get_rag_service,
)

__all__ = [
    # OCR
    "TrOCRTridisService",
    "TrOCRMedievalService",
    "Qwen2VLCATMuSService",
    "ModalPaddleOCRService",
    "GeminiService",
    "GPTService",
    "get_ocr_service",
    # Correction
    "SkipCorrectionService",
    "ByT5CorrectionService",
    "get_correction_service",
    # RAG
    "RAGService",
    "get_rag_service",
    # LLM
    "GeminiLLMService",
    "OpenAILLMService",
    "get_llm_service",
]
