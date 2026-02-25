import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from src.backend.services.llm_services import (
    GeminiService,
    GPTService,
    get_llm_service,
)
from src.backend.services.skip_service import SkipService

# --- GeminiService Tests ---
@patch("src.backend.services.llm_services.genai.Client")
def test_gemini_service_init(mock_client):
    # No API Key
    srv_empty = GeminiService()
    assert srv_empty.client is None
    
    # Valid API Key
    srv_valid = GeminiService(api_key="valid-key", model="gemini-1.5-pro")
    assert srv_valid.client is not None
    assert srv_valid.api_key == "valid-key"
    mock_client.assert_called_with(api_key="valid-key")

@patch("src.backend.services.llm_services.genai.Client")
def test_gemini_service_init_exception(mock_client):
    # Setup mock to raise Exception immediately on client creation
    mock_client.side_effect = Exception("Auth Failure")
    srv = GeminiService(api_key="bad-key")
    assert srv.client is None

@pytest.mark.asyncio
async def test_gemini_service_generate_no_client():
    srv = GeminiService() # No api_key
    chunks = [chunk async for chunk in srv.generate("Test prompt", None)]
    assert chunks == ["[ERROR] GEMINI_API_KEY/GOOGLE_API_KEY not set"]

@pytest.mark.asyncio
@patch("src.backend.services.llm_services.genai.Client")
async def test_gemini_service_generate_success(mock_client):
    srv = GeminiService(api_key="valid-key", model="gemini")
    
    # Setup mock stream payload
    mock_stream = MagicMock()
    chunk1 = MagicMock()
    chunk1.text = "Hello "
    chunk2 = MagicMock()
    chunk2.text = "World"
    
    # Simulate an empty chunk that gets skipped securely
    chunk3_empty = MagicMock()
    chunk3_empty.text = ""
    
    mock_stream.__iter__.return_value = [chunk1, chunk2, chunk3_empty]
    srv.client.models.generate_content_stream.return_value = mock_stream
    
    chunks = [c async for c in srv.generate("Test prompt", b"img-data")]
    assert chunks == ["Hello ", "World"]
    
    # Check that image was successfully passed along via byte array parts correctly
    srv.client.models.generate_content_stream.assert_called_once()
    kwargs = srv.client.models.generate_content_stream.call_args[1]
    assert len(kwargs["contents"]) == 2  # Text + Image Part

@pytest.mark.asyncio
@patch("src.backend.services.llm_services.genai.Client")
async def test_gemini_service_generate_exception(mock_client):
    srv = GeminiService(api_key="valid-key", model="gemini")
    srv.client.models.generate_content_stream.side_effect = Exception("Model is down")
    
    chunks = [c async for c in srv.generate("Test prompt")]
    assert chunks == ["[ERROR] Model is down"]


# --- GPTService Tests ---
@patch("src.backend.services.llm_services.OpenAI")
def test_gpt_service_init(mock_openai):
    # Valid API Key
    srv_valid = GPTService(api_key="valid-key", model="gpt-4o")
    assert srv_valid._client is not None
    assert srv_valid.api_key == "valid-key"
    mock_openai.assert_called_with(api_key="valid-key")

@patch("src.backend.services.llm_services.OpenAI")
def test_gpt_service_init_exception(mock_openai):
    mock_openai.side_effect = Exception("Auth Failure")
    srv = GPTService(api_key="bad-key")
    assert srv._client is None

@pytest.mark.asyncio
async def test_gpt_service_generate_no_client():
    srv = GPTService() # No api_key means it will try OS env, we'll patch OS if needed or it fails cleanly
    srv._client = None
    chunks = [chunk async for chunk in srv.generate("Test prompt")]
    assert chunks == ["[ERROR] OPENAI_API_KEY not set"]

@pytest.mark.asyncio
@patch("src.backend.services.llm_services.OpenAI")
async def test_gpt_service_generate_success(mock_openai):
    srv = GPTService(api_key="valid-key", model="gpt-4o")
    
    # Setup exact choices output payload formats mocking OpenAI schema structure properly
    chunk1 = MagicMock()
    chunk1.choices[0].delta.content = "Hello "
    chunk2 = MagicMock()
    chunk2.choices[0].delta.content = "GPT"
    chunk_empty = MagicMock()
    chunk_empty.choices[0].delta.content = None # simulates stopping
    
    srv._client.chat.completions.create.return_value = [chunk1, chunk2, chunk_empty]
    
    # Provide image explicitly passing base64 conversion formatting
    chunks = [c async for c in srv.generate("Test prompt", b"img-data")]
    assert chunks == ["Hello ", "GPT"]
    
    srv._client.chat.completions.create.assert_called_once()
    kwargs = srv._client.chat.completions.create.call_args[1]
    assert len(kwargs["messages"][1]["content"]) == 2 # text + image payload list

@pytest.mark.asyncio
@patch("src.backend.services.llm_services.OpenAI")
async def test_gpt_service_generate_exception(mock_openai):
    srv = GPTService(api_key="valid-key")
    srv._client.chat.completions.create.side_effect = Exception("Model timeout")
    
    chunks = [c async for c in srv.generate("Test")]
    assert chunks == ["[ERROR] Model timeout"]


# --- Factories Tests ---
def test_get_llm_service():
    # OpenAI factory
    openai_srv = get_llm_service("openai", {"openai": "test"}, "gpt-4")
    assert isinstance(openai_srv, GPTService)
    assert openai_srv.api_key == "test"
    
    # Gemini factory
    gemini_srv = get_llm_service("gemini", {"gemini": "test-g"}, "gemini-1")
    assert isinstance(gemini_srv, GeminiService)
    assert gemini_srv.api_key == "test-g"
    
    # Skip factory
    skip_srv = get_llm_service("skip")
    assert isinstance(skip_srv, SkipService)
    
    # Exception invalid definitions
    with pytest.raises(ValueError, match="No valid LLM service found"):
        get_llm_service("invalid-model")
