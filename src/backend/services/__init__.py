"""
Services module - exports all service classes and factory functions.
"""

from .correction_services import (
    CorrectionService,
    get_correction_service,
)
from .llm_services import (
    GeminiLLMService,
    OpenAILLMService,
    get_llm_service,
)
from .models import get_available_models
from .ocr_services import (
    PaddleService,
    QwenService,
    TrOCRMedievalService,
    TrOCRTridisService,
    get_ocr_service,
)
from .pipeline import Pipeline, save_pipeline_result
from .rag_services import (
    RAGService,
    get_rag_service,
)
from .skip_service import SkipService

__all__ = [
    # OCR
    "TrOCRTridisService",
    "TrOCRMedievalService",
    "QwenService",
    "PaddleService",
    "get_ocr_service",
    # Correction
    "CorrectionService",
    "get_correction_service",
    # RAG
    "RAGService",
    "get_rag_service",
    # LLM
    "GeminiLLMService",
    "OpenAILLMService",
    "get_llm_service",
    # Pipeline
    "Pipeline",
    "save_pipeline_result",
    "SkipService",
    # Models
    "get_available_models",
]
