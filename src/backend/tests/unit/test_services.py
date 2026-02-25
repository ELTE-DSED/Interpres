import pytest

from src.backend.services.ocr_services import (
    PaddleService,
    QwenService,
    TrOCRMedievalService,
    TrOCRTridisService,
    get_ocr_service,
)
from src.backend.services.skip_service import SkipService

def test_get_ocr_service_trocr_tridis():
    service = get_ocr_service("trocr", "trocr-tridis")
    assert isinstance(service, TrOCRTridisService)

def test_get_ocr_service_trocr_medieval():
    service = get_ocr_service("trocr", "medieval-variant")
    assert isinstance(service, TrOCRMedievalService)
    assert service.variant == "medieval-variant"

def test_get_ocr_service_qwen():
    service = get_ocr_service("qwen2vl-catmus")
    assert isinstance(service, QwenService)

def test_get_ocr_service_paddle():
    service = get_ocr_service("paddleocr")
    assert isinstance(service, PaddleService)

def test_get_ocr_service_skip():
    service = get_ocr_service("skip")
    assert isinstance(service, SkipService)

def test_get_ocr_service_invalid():
    with pytest.raises(ValueError, match="Unsupported OCR model"):
        get_ocr_service("invalid_model")
        
def test_get_ocr_service_invalid_trocr_variant():
    with pytest.raises(ValueError, match="Unsupported TrOCR model variant"):
        get_ocr_service("trocr", "invalid-variant")
