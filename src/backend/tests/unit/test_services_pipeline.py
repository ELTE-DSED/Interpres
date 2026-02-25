import pytest
from unittest.mock import AsyncMock, patch

from src.backend.services.interfaces import OCRInterface, CorrectionInterface, RAGInterface, LLMInterface
from src.backend.services.pipeline import Pipeline
from src.backend.services.skip_service import SkipService

class MockOCR(OCRInterface):
    def is_skip(self) -> bool: return False
    async def process(self, image_data: bytes, **kwargs) -> list[str]:
        return ["Fake", "OCR", "Line"]

class MockCorrection(CorrectionInterface):
    def is_skip(self) -> bool: return False
    async def correct(self, text_lines: list[str], **kwargs) -> list[str]:
        return ["Corrected", "OCR", "Line"]

class MockRAG(RAGInterface):
    def is_skip(self) -> bool: return False
    async def retrieve(self, queries: list[str], **kwargs) -> list[dict]:
        return [{"source": "mock.txt", "text": "Mock Context", "table": "mock"}]

class MockLLM(LLMInterface):
    def is_skip(self) -> bool: return False
    async def generate(self, prompt: str, **kwargs):
        # Async generator
        yield '{"translation": "Mock Translation", "note": "Mock Note"}'

class MockErrorOCR(OCRInterface):
    def is_skip(self) -> bool: return False
    async def process(self, image_data: bytes, **kwargs) -> list[str]:
        return ["[ERROR] Something went wrong with OCR"]

@pytest.mark.asyncio
async def test_pipeline_stream_happy_path():
    pipeline = Pipeline(
        ocr=MockOCR(),
        correction=MockCorrection(),
        rag=MockRAG(),
        llm=MockLLM()
    )
    
    events = []
    async for event in pipeline.stream(b"fake_image", "Prompt"):
        events.append(event)
        
    stages = [e.get("stage") for e in events]
    
    assert "ocr" in stages
    assert "ocr_chunk" in stages
    assert "correction" in stages
    assert "rag" in stages
    assert "llm" in stages
    assert "done" in stages
    
    # Check final result payload
    done_event = next(e for e in events if e.get("stage") == "done")
    assert done_event["status"] == "completed"
    
    result = done_event["result"]
    assert result["ocr_text"] == "Fake OCR Line"
    assert result["corrected_text"] == "Corrected OCR Line"
    assert len(result["rag_context"]) == 1
    assert "Mock Context" in result["rag_context"][0]
    assert result["translation"] == "Mock Translation"
    assert result["note"] == "Mock Note"

@pytest.mark.asyncio
async def test_pipeline_stream_with_skips():
    pipeline = Pipeline(
        ocr=MockOCR(),
        correction=SkipService(),
        rag=SkipService(),
        llm=MockLLM() # Still runs LLM on pure OCR input
    )
    
    events = []
    async for event in pipeline.stream(b"fake_image", "Prompt"):
        events.append(event)
        
    # Check that skipped services emitted skip events
    assert any(e.get("stage") == "correction" and e.get("status") == "skipped" for e in events)
    assert any(e.get("stage") == "rag" and e.get("status") == "skipped" for e in events)
    
    # LLM should still produce output
    done_event = next(e for e in events if e.get("stage") == "done")
    result = done_event["result"]
    assert result["ocr_text"] == "Fake OCR Line"
    assert result["corrected_text"] == "Fake OCR Line" # Passthrough
    assert result["rag_context"] == [] # Skipped
    assert result["translation"] == "Mock Translation"

@pytest.mark.asyncio
async def test_pipeline_stream_error_handling():
    pipeline = Pipeline(
        ocr=MockErrorOCR(),
        correction=SkipService(),
        rag=SkipService(),
        llm=SkipService()
    )
    
    events = []
    async for event in pipeline.stream(b"fake_image", "Prompt"):
        events.append(event)
        
    # The pipeline should yield an error event and gracefully exit the loop
    error_event = next(e for e in events if e.get("status") == "error")
    assert error_event["stage"] == "ocr"
    assert "[ERROR] Something went wrong" in error_event["result"]
    
    # The stream should terminate, no done event
    assert not any(e.get("stage") == "done" for e in events)

@pytest.mark.asyncio
async def test_pipeline_run_helper():
    """Test the .run() wrapper for non-streaming environments."""
    pipeline = Pipeline(
        ocr=MockOCR(),
        correction=SkipService(),
        rag=SkipService(),
        llm=MockLLM()
    )
    
    result = await pipeline.run(b"fake_image", "Prompt")
    
    assert result["ocr_text"] == "Fake OCR Line"
    assert result["translation"] == "Mock Translation"

@pytest.mark.asyncio
async def test_pipeline_run_error_raises_exception():
    """Test the .run() wrapper raises RuntimeError if the stream yields an error."""
    pipeline = Pipeline(
        ocr=MockErrorOCR(),
        correction=SkipService(),
        rag=SkipService(),
        llm=SkipService()
    )
    
    with pytest.raises(RuntimeError) as exc:
        await pipeline.run(b"fake_image", "Prompt")
        
    assert "Pipeline failed" in str(exc.value)
    assert "[ERROR]" in str(exc.value)
