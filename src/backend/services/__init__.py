"""
Services module - exports all service classes and factory functions.
"""
from .ocr_services import (
    TrOCRTridisService,
    TrOCRMedievalService,
    Qwen2VLCATMuSService,
    PaddleOCRService,
    GeminiService,
    GPTService,
    get_ocr_service,
)

from .correction_services import (
    SkipCorrectionService,
    LocalCorrectionService,
    RemoteCorrectionService,
    get_correction_service,
)

from .rag_services import (
    PlaceholderRAGService,
    ChromaDBRAGService,
    get_rag_service,
)

from .llm_services import (
    SkipLLMService,
    GeminiLLMService,
    OpenAILLMService,
    LocalLLMService,
    get_llm_service,
)

__all__ = [
    # OCR
    "TrOCRTridisService",
    "TrOCRMedievalService",
    "Qwen2VLCATMuSService",
    "PaddleOCRService",
    "GeminiService",
    "GPTService",
    "get_ocr_service",
    # Correction
    "SkipCorrectionService",
    "LocalCorrectionService",
    "RemoteCorrectionService",
    "get_correction_service",
    # RAG
    "PlaceholderRAGService",
    "ChromaDBRAGService",
    "get_rag_service",
    # LLM
    "SkipLLMService",
    "GeminiLLMService",
    "OpenAILLMService",
    "LocalLLMService",
    "get_llm_service",
]
