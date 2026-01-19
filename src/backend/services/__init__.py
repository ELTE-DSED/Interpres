"""
Services module - exports all service classes and factory functions.
"""
from .ocr_services import (
    TrOCRTridisService,
    TrOCRMedievalService,
    Qwen2VLCATMuSService,
    ModalPaddleOCRService,
    GeminiService,
    GPTService,
    get_ocr_service,
)

from .correction_services import (
    SkipCorrectionService,
    get_correction_service,
)

from .rag_services import (
    HybridRAGService,
    get_rag_service,
)

from .llm_services import (
    GeminiLLMService,
    OpenAILLMService,
    get_llm_service,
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
    "get_correction_service",
    # RAG
    "HybridRAGService",
    "get_rag_service",
    # LLM
    "GeminiLLMService",
    "OpenAILLMService",
    "get_llm_service",
]
