import pytest
from unittest.mock import patch, AsyncMock

from src.backend.services.correction_services import (
    CorrectionService,
    get_correction_service,
)
from src.backend.services.skip_service import SkipService

def test_correction_service_init():
    srv = CorrectionService("byt5-yayamomt")
    assert srv.repo_id == "yayamomt/byt5-medieval-ocr-correction"
    
    srv2 = CorrectionService("byt5-wnkh")
    assert srv2.repo_id == "wnkh/interpres-ocr-correction"

def test_correction_service_init_invalid():
    with pytest.raises(ValueError, match="Invalid ByT5 variant"):
        CorrectionService("unknown")

def test_get_correction_service():
    srv = get_correction_service("byt5", "byt5-wnkh")
    assert isinstance(srv, CorrectionService)
    assert srv.repo_id == "wnkh/interpres-ocr-correction"
    
    skip_srv = get_correction_service("skip")
    assert isinstance(skip_srv, SkipService)

@pytest.mark.asyncio
@patch("src.backend.services.interfaces.CorrectionInterface._get_service")
async def test_correction_service_correct(mock_get_service):
    # This tests `super().correct(lines)` passing all the way upwards targeting the Base Interface!
    srv = CorrectionService("byt5-wnkh")
    
    # Mock Modal return value for aio() wrapper properly!
    mock_service = mock_get_service.return_value
    mock_service.correct.remote.aio = AsyncMock(return_value=["Corrected 1", "Corrected 2"])
    
    res = await srv.correct(["Bad 1", "Bad 2"])
    
    assert res == ["Corrected 1", "Corrected 2"]
    mock_service.correct.remote.aio.assert_called_once_with(["Bad 1", "Bad 2"], srv.repo_id)
