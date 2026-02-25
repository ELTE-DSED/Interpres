import pytest
from src.backend.services.skip_service import SkipService

@pytest.mark.asyncio
async def test_skip_service():
    srv = SkipService()
    
    assert srv.is_skip() is True
    
    # OCR
    res_ocr = await srv.process(b"dummy image")
    assert res_ocr == []
    
    # Correction
    res_corr = await srv.correct(["Line 1", "Line 2"])
    assert res_corr == ["Line 1", "Line 2"]
    
    # RAG
    res_rag = await srv.retrieve(["query 1"])
    assert res_rag == []
    
    # LLM
    chunks = [c async for c in srv.generate("Translate")]
    assert chunks == [""]
