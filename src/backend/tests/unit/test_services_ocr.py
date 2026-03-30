"""Tests for OCR services and the get_ocr_service factory."""

from unittest.mock import AsyncMock, patch

import pytest
from src.backend.services.ocr_services import (
    PaddleService,
    QwenService,
    TrOCRMedievalService,
    TrOCRTridisService,
    get_ocr_service,
)
from src.backend.services.skip_service import SkipService

# ── PaddleService ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_paddle_process_success(mock_get_service):
    srv = PaddleService()
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(return_value=["Line 1", "Line 2"])
    res = await srv.process(b"valid_image_bytes")
    assert res == ["Line 1", "Line 2"]
    mock_svc.process.remote.aio.assert_called_once_with(b"valid_image_bytes")


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_paddle_process_invalid_input(mock_get_service):
    srv = PaddleService()
    res = await srv.process("not_bytes")
    assert "[ERROR] Invalid image input type:" in res[0]
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_paddle_process_modal_exception(mock_get_service):
    srv = PaddleService()
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(side_effect=Exception("GPU OOM"))
    res = await srv.process(b"valid_bytes")
    assert res == ["[ERROR] Modal execution failed: GPU OOM"]


# ── TrOCRTridisService ───────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_trocr_tridis_process_success(mock_get_service):
    srv = TrOCRTridisService()
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(return_value=["Manuscript Text"])
    res = await srv.process(b"manuscript_image")
    assert res == ["Manuscript Text"]
    mock_svc.process.remote.aio.assert_called_once_with(b"manuscript_image")


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_trocr_tridis_process_invalid_input(mock_get_service):
    srv = TrOCRTridisService()
    res = await srv.process(12345)
    assert "[ERROR] Invalid image input type: <class 'int'>" in res[0]
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_trocr_tridis_process_modal_error(mock_get_service):
    srv = TrOCRTridisService()
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(side_effect=Exception("TrOCR failed"))
    res = await srv.process(b"image")
    assert res == ["[ERROR] Modal execution failed: TrOCR failed"]


# ── TrOCRMedievalService ─────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_trocr_medieval_process_passes_variant(mock_get_service):
    srv = TrOCRMedievalService(variant="medieval-custom")
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(return_value=["Medieval Text"])
    res = await srv.process(b"medieval_img")
    assert res == ["Medieval Text"]
    mock_svc.process.remote.aio.assert_called_once_with(b"medieval_img", "medieval-custom")


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_trocr_medieval_process_invalid_input(mock_get_service):
    srv = TrOCRMedievalService(variant="medieval-base")
    res = await srv.process(None)
    assert "[ERROR] Invalid image input type: <class 'NoneType'>" in res[0]
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_trocr_medieval_process_modal_exception(mock_get_service):
    srv = TrOCRMedievalService(variant="medieval-base")
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(side_effect=Exception("Cold start failed"))
    res = await srv.process(b"image")
    assert res == ["[ERROR] Modal execution failed: Cold start failed"]


def test_trocr_medieval_stores_variant():
    srv = TrOCRMedievalService(variant="medieval-v2")
    assert srv.variant == "medieval-v2"


# ── QwenService ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_qwen_process_success(mock_get_service):
    srv = QwenService()
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(return_value=["Qwen OCR result"])
    res = await srv.process(b"qwen_image")
    assert res == ["Qwen OCR result"]
    mock_svc.process.remote.aio.assert_called_once_with(b"qwen_image")


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_qwen_process_invalid_input(mock_get_service):
    srv = QwenService()
    res = await srv.process([1, 2, 3])
    assert "[ERROR] Invalid image input type: <class 'list'>" in res[0]
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_qwen_process_modal_error(mock_get_service):
    srv = QwenService()
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(side_effect=Exception("Qwen VLM timeout"))
    res = await srv.process(b"image")
    assert res == ["[ERROR] Modal execution failed: Qwen VLM timeout"]


# ── get_ocr_service factory ──────────────────────────────────────────────────


def test_get_ocr_service_trocr_tridis():
    srv = get_ocr_service("trocr", "trocr-tridis")
    assert isinstance(srv, TrOCRTridisService)


def test_get_ocr_service_trocr_medieval():
    srv = get_ocr_service("trocr", "medieval-latin")
    assert isinstance(srv, TrOCRMedievalService)
    assert srv.variant == "medieval-latin"


def test_get_ocr_service_trocr_unsupported_variant():
    with pytest.raises(ValueError, match="Unsupported TrOCR model variant"):
        get_ocr_service("trocr", "unknown-variant")


def test_get_ocr_service_trocr_none_variant():
    with pytest.raises(ValueError, match="Unsupported TrOCR model variant"):
        get_ocr_service("trocr", None)


def test_get_ocr_service_qwen():
    srv = get_ocr_service("qwen2vl-catmus")
    assert isinstance(srv, QwenService)


def test_get_ocr_service_paddle():
    srv = get_ocr_service("paddleocr")
    assert isinstance(srv, PaddleService)


def test_get_ocr_service_skip():
    srv = get_ocr_service("skip")
    assert isinstance(srv, SkipService)


def test_get_ocr_service_unsupported_model():
    with pytest.raises(ValueError, match="Unsupported OCR model"):
        get_ocr_service("tesseract")
