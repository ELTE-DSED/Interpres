"""
Model Registry - Available models and their configurations
"""

from dataclasses import dataclass, field
from typing import Literal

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
    sub_models: list[dict] = field(default_factory=list)  # Available sub-model options


# TrOCR Medieval variants (from medieval-data HuggingFace)
# Maps internal ID to user-friendly display name
# Unified TrOCR Variants
TROCR_MODELS = [
    {"id": "trocr-tridis", "name": "Tridis v2 (13th-15th c.)"},
    {"id": "trocr-medieval-base", "name": "Medieval Base"},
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

GEMINI_MODELS = [
    {"id": "gemini-2.5-flash", "name": "Gemini 2.5 Flash"},
    {"id": "gemini-2.5-flash-lite", "name": "Gemini 2.5 Flash Lite"},
    {"id": "gemini-3.0-flash", "name": "Gemini 3.0 Flash"},
]

OPENAI_MODELS = [
    {"id": "gpt-4o", "name": "GPT-4o"},
    {"id": "gpt-4o-mini", "name": "GPT-4o Mini"},
]

# Available OCR Models
OCR_MODELS: dict[str, ModelConfig] = {
    # TrOCR-based (Local)
    "trocr": ModelConfig(
        id="trocr",
        name="TrOCR",
        provider="local",
        description="Transformer-based OCR for historical manuscripts",
        accepts_model_input=False,
        default_model="trocr-tridis",
        sub_models=TROCR_MODELS,
    ),
    # VLM-based (Local)
    "qwen2vl-catmus": ModelConfig(
        id="qwen2vl-catmus",
        name="Qwen2-VL CATMuS",
        provider="local",
        description="medieval-data/qwen2-vl-2b-catmus - Vision-language OCR",
    ),
    # Traditional (Local)
    "paddleocr": ModelConfig(
        id="paddleocr", name="PaddleOCR", provider="local", description="PaddlePaddle OCR - Fast traditional OCR"
    ),
    # API-based
    "gemini": ModelConfig(
        id="gemini",
        name="Gemini",
        provider="api",
        description="Google Gemini API",
        requires_api_key=True,
        api_key_provider="gemini",
        accepts_model_input=False,
        default_model="gemini-2.0-flash",
        sub_models=GEMINI_MODELS,
    ),
    "gpt": ModelConfig(
        id="gpt",
        name="GPT",
        provider="api",
        description="OpenAI GPT API",
        requires_api_key=True,
        api_key_provider="openai",
        accepts_model_input=False,
        default_model="gpt-4o",
        sub_models=OPENAI_MODELS,
    ),
}

# Available Correction Models
CORRECTION_MODELS: dict[str, ModelConfig] = {
    "skip": ModelConfig(
        id="skip", name="Skip Correction", provider="local", description="Skip text correction step entirely"
    ),
    "byt5": ModelConfig(
        id="byt5",
        name="ByT5 OCR Correction",
        provider="local",
        description="Fine-tuned ByT5 for medieval OCR error correction",
        default_model="byt5-wnkh",
        sub_models=[
            {"id": "byt5-yayamomt", "name": "Yayamomt"},
            {"id": "byt5-wnkh", "name": "Wnkh"},
        ],
    ),
}

# Available LLM Models
LLM_MODELS: dict[str, ModelConfig] = {
    "gemini": ModelConfig(
        id="gemini",
        name="Gemini",
        provider="api",
        description="Google Gemini API",
        requires_api_key=True,
        api_key_provider="gemini",
        accepts_model_input=False,
        default_model="gemini-2.0-flash",
        sub_models=GEMINI_MODELS,
    ),
    "openai": ModelConfig(
        id="openai",
        name="OpenAI",
        provider="api",
        description="OpenAI GPT API",
        requires_api_key=True,
        api_key_provider="openai",
        accepts_model_input=False,
        default_model="gpt-4o",
        sub_models=OPENAI_MODELS,
    ),
}

# Available RAG Models
RAG_MODELS: dict[str, ModelConfig] = {
    "lancedb": ModelConfig(
        id="lancedb", name="LanceDB", provider="local", description="Local vector RAG with all-MiniLM-L6-v2"
    ),
    "skip": ModelConfig(
        id="skip", name="Skip RAG", provider="local", description="Skip retrieval-augmented generation"
    ),
}


def get_available_models() -> dict[str, list[dict]]:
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
