"""Tests for ByT5 CorrectionService and get_correction_service factory."""

from unittest.mock import AsyncMock, patch

import pytest
from src.backend.services.correction_services import (
    BYT5_VARIANTS,
    CorrectionService,
    get_correction_service,
)
from src.backend.services.skip_service import SkipService

# ── CorrectionService init ───────────────────────────────────────────────────


def test_init_valid_yayamomt():
    srv = CorrectionService("byt5-yayamomt")
    assert srv.repo_id == "yayamomt/byt5-medieval-ocr-correction"


def test_init_valid_wnkh():
    srv = CorrectionService("byt5-wnkh")
    assert srv.repo_id == "wnkh/interpres-ocr-correction"


def test_init_all_known_variants():
    for variant_id, repo in BYT5_VARIANTS.items():
        srv = CorrectionService(variant_id)
        assert srv.repo_id == repo


def test_init_invalid_variant():
    with pytest.raises(ValueError, match="Invalid ByT5 variant"):
        CorrectionService("unknown")


# ── CorrectionService.correct ────────────────────────────────────────────────


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.CorrectionInterface._get_service")
async def test_correct_success(mock_get_service):
    srv = CorrectionService("byt5-wnkh")
    mock_svc = mock_get_service.return_value
    mock_svc.correct.remote.aio = AsyncMock(return_value=["Fixed 1", "Fixed 2"])
    res = await srv.correct(["Bad 1", "Bad 2"])
    assert res == ["Fixed 1", "Fixed 2"]
    mock_svc.correct.remote.aio.assert_called_once_with(["Bad 1", "Bad 2"], srv.repo_id)


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.CorrectionInterface._get_service")
async def test_correct_empty_input(mock_get_service):
    srv = CorrectionService("byt5-wnkh")
    res = await srv.correct([])
    assert res == []
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.CorrectionInterface._get_service")
async def test_correct_all_whitespace_lines(mock_get_service):
    srv = CorrectionService("byt5-wnkh")
    res = await srv.correct(["   ", "\t", "\n"])
    assert res == ["   ", "\t", "\n"]
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.CorrectionInterface._get_service")
async def test_correct_preserves_empty_lines(mock_get_service):
    srv = CorrectionService("byt5-wnkh")
    mock_svc = mock_get_service.return_value
    mock_svc.correct.remote.aio = AsyncMock(return_value=["Fixed A", "Fixed C"])
    res = await srv.correct(["A", "", "C"])
    assert res == ["Fixed A", "", "Fixed C"]
    mock_svc.correct.remote.aio.assert_called_once_with(["A", "C"], srv.repo_id)


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.CorrectionInterface._get_service")
async def test_correct_modal_exception(mock_get_service):
    srv = CorrectionService("byt5-wnkh")
    mock_svc = mock_get_service.return_value
    mock_svc.correct.remote.aio = AsyncMock(side_effect=Exception("GPU OOM"))
    res = await srv.correct(["text"])
    assert len(res) == 1
    assert "[ERROR] ByT5 correction failed: GPU OOM" in res[0]


# ── get_correction_service factory ───────────────────────────────────────────


def test_factory_byt5_returns_correction_service():
    srv = get_correction_service("byt5", "byt5-wnkh")
    assert isinstance(srv, CorrectionService)
    assert srv.repo_id == "wnkh/interpres-ocr-correction"


def test_factory_skip_returns_skip_service():
    srv = get_correction_service("skip")
    assert isinstance(srv, SkipService)


def test_factory_unknown_falls_through_to_skip():
    srv = get_correction_service("anything-else")
    assert isinstance(srv, SkipService)
