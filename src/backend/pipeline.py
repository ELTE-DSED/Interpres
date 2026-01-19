from typing import Dict, Any, List, Optional
import asyncio
from interfaces import OCRInterface, CorrectionInterface, RAGInterface, LLMInterface
from services import (
    ModalPaddleOCRService, SkipCorrectionService, HybridRAGService, GeminiLLMService,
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
        self.ocr = ocr or ModalPaddleOCRService()
        self.correction = correction or SkipCorrectionService()
        self.rag = rag or HybridRAGService()
        self.llm = llm or GeminiLLMService()

    @classmethod
    def from_model_ids(
        cls,
        ocr_model: str = "paddleocr",
        correction_model: str = "skip",
        rag_model: str = "chromadb",
        llm_model: str = "local-llm",
        api_keys: Optional[Dict[str, str]] = None,
        ocr_model_variant: Optional[str] = None,
        llm_model_variant: Optional[str] = None,
    ) -> "Pipeline":
        """Create pipeline with specified model IDs, optional API keys, and model variants."""
        return cls(
            ocr=get_ocr_service(ocr_model, api_keys=api_keys, model_variant=ocr_model_variant),
            correction=get_correction_service(correction_model),
            rag=get_rag_service(rag_model, api_keys=api_keys),
            llm=get_llm_service(llm_model, api_keys=api_keys, model_variant=llm_model_variant),
        )

    async def run(self, image_input: Any, prompt: str, collection_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Runs the full pipeline by consuming the streaming generator.
        Returns the final result from the 'done' event.
        Throws RuntimeError if the pipeline fails or returns an error event.
        """
        final_result = None
        error_message = None
        
        async for event in self.run_streaming(image_input, prompt, collection_names):
            if event.get("stage") == "done":
                final_result = event.get("result")
            elif event.get("status") == "failed" or event.get("stage") == "error":
                # Capture error details
                error_message = event.get("message") or event.get("result") or event.get("error") or "Unknown error"
        
        if error_message:
            raise RuntimeError(f"Pipeline failed: {error_message}")
             
        if not final_result:
            raise RuntimeError("Pipeline finished without returning a result.")
             
        return final_result

    async def run_streaming(self, image_input: Any, prompt: str, collection_names: Optional[List[str]] = None):
        """
        Runs the full pipeline with streaming status updates.
        Yields status events as dict: {"stage": str, "status": str, "result"?: Any}
        Also yields chunk events for streaming text: {"stage": "<stage>_chunk", "chunk": str}
        """
        # Helper to yield text in word chunks for typewriter effect
        def chunk_text(text: str):
            """Split text into word chunks for streaming effect."""
            words = text.split(' ')
            for i, word in enumerate(words):
                if i < len(words) - 1:
                    yield word + ' '
                else:
                    yield word
        
        try:
            # Step 1: OCR
            yield {"stage": "ocr", "status": "running"}
            ocr_text = await self.ocr.process_image(image_input)
            
            # Check for error string return (e.g. Modal error captured as string)
            if ocr_text and ocr_text.startswith("[") and ("Error]" in ocr_text or "Error:" in ocr_text):
                yield {"stage": "ocr", "status": "failed", "result": ocr_text}
                return

            # Stream OCR result word by word with delay
            for chunk in chunk_text(ocr_text):
                yield {"stage": "ocr_chunk", "chunk": chunk}
                await asyncio.sleep(0.015)  # 15ms delay for typewriter effect
            yield {"stage": "ocr", "status": "completed", "result": ocr_text}
            
            # Step 2: Correction
            if isinstance(self.correction, SkipCorrectionService):
                corrected_text = ocr_text  # Just pass through
                yield {"stage": "correction", "status": "skipped", "result": "(Skipped)"}
            else:
                yield {"stage": "correction", "status": "running"}
                corrected_text = await self.correction.correct_text(ocr_text)
                
                if corrected_text.startswith("[") and ("Error]" in corrected_text or "Error:" in corrected_text):
                    yield {"stage": "correction", "status": "failed", "result": corrected_text}
                    return

                # Stream Correction result word by word with delay
                for chunk in chunk_text(corrected_text):
                    yield {"stage": "correction_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)  # 15ms delay for typewriter effect
                yield {"stage": "correction", "status": "completed", "result": corrected_text}
            
            # Step 3: RAG
            yield {"stage": "rag", "status": "running"}
            context_docs = await self.rag.retrieve_context(corrected_text, collection_names=collection_names)
            
            # Stream RAG context (join documents and stream) with delay
            if context_docs:
                rag_text = "\n\n".join(context_docs)
                for chunk in chunk_text(rag_text):
                    yield {"stage": "rag_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)  # 15ms delay for typewriter effect
            yield {"stage": "rag", "status": "completed", "result": context_docs}
            
            # Step 4: LLM with streaming - construct prompt in same order as run()
            yield {"stage": "llm", "status": "running"}
            
            # Order: User Prompt → Context → OCR Text
            prompt_parts = [prompt]
            
            if context_docs:
                context_text = "\n\n".join([f"{i}. {doc}" for i, doc in enumerate(context_docs, 1)])
                prompt_parts.append(context_text)
            
            prompt_parts.append(f"**Input**:\n{corrected_text}")
            
            full_prompt = "\n\n".join(prompt_parts)
            
            # Stream LLM response chunks (context already in prompt)
            llm_response = ""
            async for chunk in self.llm.generate_response_streaming(full_prompt, context=None):
                if chunk.startswith("[") and ("Error]" in chunk or "Error:" in chunk):
                     yield {"stage": "llm", "status": "failed", "result": chunk}
                     return
                llm_response += chunk
                yield {"stage": "llm_chunk", "chunk": chunk}
            
            yield {"stage": "llm", "status": "completed", "result": llm_response}
            
            # Done event with final prompt
            yield {"stage": "done", "status": "completed", "result": {
                "ocr_text": ocr_text,
                "corrected_text": corrected_text,
                "rag_context": context_docs,
                "llm_response": llm_response,
                "final_prompt": full_prompt  # Show exact prompt sent to LLM
            }}

        except Exception as e:
            yield {"stage": "error", "status": "failed", "message": str(e)}
            return
