"""
Pydantic schemas for API request/response models.
"""

from pydantic import BaseModel


class PipelineResponse(BaseModel):
    ocr_text: str
    corrected_text: str
    rag_context: list[str]
    llm_response: str
    final_prompt: str  # Complete prompt sent to LLM (markdown formatted)
    translation_id: int | None = None  # ID of saved translation


class ModelsResponse(BaseModel):
    ocr: list[dict]
    correction: list[dict]
    llm: list[dict]
    rag: list[dict]


class TranslationResponse(BaseModel):
    id: int
    image_name: str | None
    image_path: str | None
    ocr_model: str | None
    correction_model: str | None
    llm_model: str | None
    ocr_text: str | None
    corrected_text: str | None
    rag_context: list[str]
    llm_response: str | None
    note: str | None = None
    prompt: str | None
    final_prompt: str | None  # Complete prompt with RAG context
    created_at: str
    is_shared: bool = False
    share_id: str | None = None


class TranslationsListResponse(BaseModel):
    translations: list[TranslationResponse]
    total: int
    limit: int
    offset: int


class PromptCreate(BaseModel):
    title: str
    content: str


class PromptResponse(BaseModel):
    id: int
    title: str
    content: str
    created_at: str


class PromptsListResponse(BaseModel):
    prompts: list[PromptResponse]
