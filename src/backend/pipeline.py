from typing import Dict, Any, List, Optional
from interfaces import OCRInterface, CorrectionInterface, RAGInterface, LLMInterface
from services import (
    PaddleOCRService, SkipCorrectionService, PlaceholderRAGService, LocalLLMService,
    get_ocr_service, get_correction_service, get_rag_service, get_llm_service
)

class Pipeline:
    def __init__(
        self,
        ocr: OCRInterface = None,
        correction: CorrectionInterface = None,
        rag: RAGInterface = None,
        llm: LLMInterface = None,
    ):
        self.ocr = ocr or PaddleOCRService()
        self.correction = correction or SkipCorrectionService()
        self.rag = rag or PlaceholderRAGService()
        self.llm = llm or LocalLLMService()

    @classmethod
    def from_model_ids(
        cls,
        ocr_model: str = "paddleocr",
        correction_model: str = "skip",
        llm_model: str = "local-llm",
        api_keys: Optional[Dict[str, str]] = None,
        ocr_model_variant: Optional[str] = None,
        llm_model_variant: Optional[str] = None,
    ) -> "Pipeline":
        """Create pipeline with specified model IDs, optional API keys, and model variants."""
        return cls(
            ocr=get_ocr_service(ocr_model, api_keys=api_keys, model_variant=ocr_model_variant),
            correction=get_correction_service(correction_model),
            rag=get_rag_service(),
            llm=get_llm_service(llm_model, api_keys=api_keys, model_variant=llm_model_variant),
        )

    async def run(self, image_input: Any, prompt: str) -> Dict[str, Any]:
        """
        Runs the full pipeline:
        1. OCR: Image -> Text
        2. Correction: Text -> Corrected Text
        3. RAG: Corrected Text (as query) -> Context
        4. LLM: Prompt + Context -> Response
        """
        # Step 1: OCR
        ocr_text = await self.ocr.process_image(image_input)
        
        # Step 2: Correction
        corrected_text = await self.correction.correct_text(ocr_text)
        
        # Step 3: RAG
        context_docs = await self.rag.retrieve_context(corrected_text)
        
        # Step 4: LLM
        full_prompt = f"User Prompt: {prompt}\n\nTranscribed Text: {corrected_text}"
        llm_response = await self.llm.generate_response(full_prompt, context=context_docs)

        return {
            "ocr_text": ocr_text,
            "corrected_text": corrected_text,
            "rag_context": context_docs,
            "llm_response": llm_response
        }
