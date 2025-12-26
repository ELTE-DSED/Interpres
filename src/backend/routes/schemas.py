"""
Pydantic schemas for API request/response models.
"""
from pydantic import BaseModel
from typing import Optional, List


class PipelineResponse(BaseModel):
    ocr_text: str
    corrected_text: str
    rag_context: list[str]
    llm_response: str
    final_prompt: str  # Complete prompt sent to LLM (markdown formatted)
    translation_id: Optional[int] = None  # ID of saved translation


class ModelsResponse(BaseModel):
    ocr: list[dict]
    correction: list[dict]
    llm: list[dict]
    rag: list[dict]


class TranslationResponse(BaseModel):
    id: int
    image_name: Optional[str]
    image_path: Optional[str]
    ocr_model: Optional[str]
    correction_model: Optional[str]
    llm_model: Optional[str]
    ocr_text: Optional[str]
    corrected_text: Optional[str]
    rag_context: List[str]
    llm_response: Optional[str]
    prompt: Optional[str]
    final_prompt: Optional[str]  # Complete prompt with RAG context
    created_at: str


class TranslationsListResponse(BaseModel):
    translations: List[TranslationResponse]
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
    prompts: List[PromptResponse]
