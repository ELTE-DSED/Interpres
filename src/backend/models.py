"""
Model Registry - Available models and their configurations
"""
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

ModelType = Literal["ocr", "correction", "rag", "llm"]
ProviderType = Literal["local", "api"]

@dataclass
class ModelConfig:
    id: str
    name: str
    provider: ProviderType
    description: str
    requires_api_key: bool = False
    api_key_provider: str = ""  # Which API key provider (gemini, openai, etc.)
    accepts_model_input: bool = False  # Whether user can type custom model name
    default_model: str = ""  # Default model name for API models
    sub_models: List[str] = field(default_factory=list)  # Available sub-model options

# TrOCR Medieval variants (from medieval-data HuggingFace)
# Maps internal ID to user-friendly display name
TROCR_MEDIEVAL_VARIANTS = [
    {"id": "trocr-medieval-base", "name": "Base"},
    {"id": "trocr-medieval-castilian-hybrida", "name": "Castilian Hybrida"},
    {"id": "trocr-medieval-cursiva", "name": "Cursiva"},
    {"id": "trocr-medieval-humanistica", "name": "Humanistica"},
    {"id": "trocr-medieval-latin-caroline", "name": "Latin Caroline"},
    {"id": "trocr-medieval-praegothica", "name": "Praegothica"},
    {"id": "trocr-medieval-print", "name": "Print"},
    {"id": "trocr-medieval-semihybrida", "name": "Semihybrida"},
    {"id": "trocr-medieval-semitextualis", "name": "Semitextualis"},
    {"id": "trocr-medieval-textualis", "name": "Textualis"},
]

# Available OCR Models
OCR_MODELS: Dict[str, ModelConfig] = {
    # TrOCR-based (Local)
    "trocr-tridis": ModelConfig(
        id="trocr-tridis",
        name="TrOCR Tridis v2",
        provider="local",
        description="magistermilitum/tridis_v2 - Historical manuscripts"
    ),
    "trocr-medieval": ModelConfig(
        id="trocr-medieval",
        name="TrOCR Medieval",
        provider="local",
        description="CATMuS Medieval Latin models",
        sub_models=TROCR_MEDIEVAL_VARIANTS
    ),
    
    # VLM-based (Local)
    "qwen2vl-catmus": ModelConfig(
        id="qwen2vl-catmus",
        name="Qwen2-VL CATMuS",
        provider="local",
        description="medieval-data/qwen2-vl-2b-catmus - Vision-language OCR"
    ),
    
    # Traditional (Local)
    "paddleocr": ModelConfig(
        id="paddleocr",
        name="PaddleOCR",
        provider="local",
        description="PaddlePaddle OCR - Fast traditional OCR"
    ),
    
    # API-based
    "gemini": ModelConfig(
        id="gemini",
        name="Gemini",
        provider="api",
        description="Google Gemini API",
        requires_api_key=True,
        api_key_provider="gemini",
        accepts_model_input=True,
        default_model="gemini-2.5-flash"
    ),
    "gpt": ModelConfig(
        id="gpt",
        name="GPT",
        provider="api",
        description="OpenAI GPT API",
        requires_api_key=True,
        api_key_provider="openai",
        accepts_model_input=True,
        default_model="gpt-4o-mini"
    ),
}

# Available Correction Models
CORRECTION_MODELS: Dict[str, ModelConfig] = {
    "skip": ModelConfig(
        id="skip",
        name="Skip Correction",
        provider="local",
        description="Skip text correction step entirely"
    ),
    "byt5-local": ModelConfig(
        id="byt5-local",
        name="ByT5 (Local)",
        provider="local",
        description="ByT5 correction model running locally"
    ),
    "byt5-api": ModelConfig(
        id="byt5-api",
        name="ByT5 (API)",
        provider="api",
        description="ByT5 via remote API endpoint"
    ),
}

# Available LLM Models
LLM_MODELS: Dict[str, ModelConfig] = {
    "skip": ModelConfig(
        id="skip",
        name="Skip Translation",
        provider="local",
        description="Skip LLM translation (OCR only)"
    ),
    "gemini": ModelConfig(
        id="gemini",
        name="Gemini",
        provider="api",
        description="Google Gemini API",
        requires_api_key=True,
        api_key_provider="gemini",
        accepts_model_input=True,
        default_model="gemini-2.5-flash"
    ),
    "openai": ModelConfig(
        id="openai",
        name="OpenAI",
        provider="api",
        description="OpenAI GPT API",
        requires_api_key=True,
        api_key_provider="openai",
        accepts_model_input=True,
        default_model="gpt-4o-mini"
    ),
    "local-llm": ModelConfig(
        id="local-llm",
        name="Local LLM",
        provider="local",
        description="Local LLM via Ollama or similar"
    ),
}

# Available RAG Models
RAG_MODELS: Dict[str, ModelConfig] = {
    "chromadb": ModelConfig(
        id="chromadb",
        name="ChromaDB (Local)",
        provider="local",
        description="Local vector RAG with BGE-M3"
    ),
    "skip": ModelConfig(
        id="skip",
        name="Skip RAG",
        provider="local",
        description="Skip context retrieval"
    ),
}

def get_available_models() -> Dict[str, List[dict]]:
    """Return all available models grouped by type."""
    return {
        "ocr": [
            {
                "id": m.id, 
                "name": m.name, 
                "description": m.description,
                "accepts_model_input": m.accepts_model_input,
                "default_model": m.default_model,
                "sub_models": m.sub_models,
            } 
            for m in OCR_MODELS.values()
        ],
        "correction": [
            {
                "id": m.id, 
                "name": m.name, 
                "description": m.description,
                "accepts_model_input": m.accepts_model_input,
                "default_model": m.default_model,
                "sub_models": m.sub_models,
            } 
            for m in CORRECTION_MODELS.values()
        ],
        "rag": [
            {
                "id": m.id, 
                "name": m.name, 
                "description": m.description,
                "accepts_model_input": m.accepts_model_input,
                "default_model": m.default_model,
                "sub_models": m.sub_models,
            } 
            for m in RAG_MODELS.values()
        ],
        "llm": [
            {
                "id": m.id, 
                "name": m.name, 
                "description": m.description,
                "accepts_model_input": m.accepts_model_input,
                "default_model": m.default_model,
                "sub_models": m.sub_models,
            } 
            for m in LLM_MODELS.values()
        ],
    }
