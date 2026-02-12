"""
Pipeline service — orchestrates OCR → Correction → RAG → LLM
and persists results to the database.
"""

import asyncio
import logging
from typing import Any

from db.translations import save_translation

from .correction_services import SkipCorrectionService, get_correction_service
from .interfaces import CorrectionInterface, LLMInterface, OCRInterface, RAGInterface
from .llm_services import GeminiLLMService, get_llm_service
from .ocr_services import ModalPaddleOCRService, get_ocr_service
from .rag_services import RAGService, get_rag_service

_logger = logging.getLogger(__name__)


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
        self.rag = rag or RAGService()
        self.llm = llm or GeminiLLMService()

    @classmethod
    def from_model_ids(
        cls,
        ocr_model: str = "paddleocr",
        correction_model: str = "skip",
        rag_model: str = "lancedb",
        llm_model: str = "gemini",
        api_keys: dict[str, str] | None = None,
        ocr_model_variant: str | None = None,
        correction_model_variant: str | None = None,
        llm_model_variant: str | None = None,
    ) -> "Pipeline":
        """Create pipeline with specified model IDs, optional API keys, and model variants."""
        return cls(
            ocr=get_ocr_service(ocr_model, api_keys=api_keys, model_variant=ocr_model_variant),
            correction=get_correction_service(correction_model, model_variant=correction_model_variant),
            rag=get_rag_service(rag_model),
            llm=get_llm_service(llm_model, api_keys=api_keys, model_variant=llm_model_variant),
        )

    async def run(self, image_input: Any, prompt: str, collection_names: list[str] | None = None) -> dict[str, Any]:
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

    async def run_streaming(self, image_input: Any, prompt: str, collection_names: list[str] | None = None):
        """
        Runs the full pipeline with streaming status updates.
        Yields status events as dict: {"stage": str, "status": str, "result"?: Any}
        Also yields chunk events for streaming text: {"stage": "<stage>_chunk", "chunk": str}
        """

        # Helper to yield text in word chunks for typewriter effect
        def chunk_text(text: str):
            """Split text into word chunks for streaming effect."""
            words = text.split(" ")
            for i, word in enumerate(words):
                if i < len(words) - 1:
                    yield word + " "
                else:
                    yield word

        def has_error(lines: list[str]) -> str | None:
            """Check if any line is an error message. Returns error string or None."""
            for line in lines:
                if line.startswith("[") and ("Error]" in line or "Error:" in line):
                    return line
            return None

        try:
            # Step 1: OCR → list[str]
            yield {"stage": "ocr", "status": "running"}
            ocr_lines = await self.ocr.process_image(image_input)

            error = has_error(ocr_lines)
            if error:
                yield {"stage": "ocr", "status": "failed", "result": error}
                return

            ocr_text = " ".join(ocr_lines)

            # Stream OCR result word by word with delay
            for chunk in chunk_text(ocr_text):
                yield {"stage": "ocr_chunk", "chunk": chunk}
                await asyncio.sleep(0.015)
            yield {"stage": "ocr", "status": "completed", "result": ocr_text}

            # Step 2: Correction → list[str] (per-line)
            if isinstance(self.correction, SkipCorrectionService):
                corrected_lines = ocr_lines  # Pass through
                corrected_text = ocr_text
                yield {"stage": "correction", "status": "skipped", "result": "(Skipped)"}
            else:
                yield {"stage": "correction", "status": "running"}
                corrected_lines = await self.correction.correct_text(ocr_lines)

                error = has_error(corrected_lines)
                if error:
                    yield {"stage": "correction", "status": "failed", "result": error}
                    return

                corrected_text = " ".join(corrected_lines)

                # Stream Correction result word by word with delay
                for chunk in chunk_text(corrected_text):
                    yield {"stage": "correction_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)
                yield {"stage": "correction", "status": "completed", "result": corrected_text}

            # Step 3: RAG
            yield {"stage": "rag", "status": "running"}
            context_docs = await self.rag.retrieve_context(corrected_text, collection_names=collection_names)

            # Stream RAG context (join documents and stream) with delay
            if context_docs:
                rag_text = "\n\n".join(context_docs)
                for chunk in chunk_text(rag_text):
                    yield {"stage": "rag_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)
            yield {"stage": "rag", "status": "completed", "result": context_docs}

            # Step 4: LLM with streaming
            yield {"stage": "llm", "status": "running"}

            # Build structured prompt: User Prompt → Context → OCR + Correction
            prompt_parts = [prompt]

            if context_docs:
                context_text = "\n\n".join([f"{i}. {doc}" for i, doc in enumerate(context_docs, 1)])
                prompt_parts.append(f"**Reference Materials**:\n{context_text}")

            # Always include raw OCR output
            prompt_parts.append(f"**OCR Text (raw)**:\n{ocr_text}")

            # Include corrected text separately if correction was applied
            if corrected_text != ocr_text:
                prompt_parts.append(f"**Corrected Text**:\n{corrected_text}")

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
            yield {
                "stage": "done",
                "status": "completed",
                "result": {
                    "ocr_text": ocr_text,
                    "corrected_text": corrected_text,
                    "rag_context": context_docs,
                    "llm_response": llm_response,
                    "final_prompt": full_prompt,  # Show exact prompt sent to LLM
                },
            }

        except Exception as e:
            yield {"stage": "error", "status": "failed", "message": str(e)}
            return


def save_pipeline_result(
    user_id: str,
    image_name: str,
    image_data: bytes,
    pipeline_result: dict[str, Any],
    prompt: str,
    ocr_model: str,
    correction_model: str,
    llm_model: str,
    rag_model: str = "lancedb",
) -> str | None:
    """
    Save pipeline result to database using a unified schema.

    Args:
        user_id: The ID of the user.
        image_name: Original filename.
        image_data: Bytes of the image.
        pipeline_result: Dictionary containing 'ocr_text', 'corrected_text',
                         'rag_context', 'llm_response', 'final_prompt'.
        prompt: User's original prompt.
        ocr_model: Name of OCR model used.
        correction_model: Name of correction model used.
        llm_model: Name of LLM model used.
        rag_model: Name of RAG model used.

    Returns:
        The ID of the saved translation, or None if failed.
    """
    try:
        translation_id = save_translation(
            user_id=user_id,
            image_name=image_name,
            image_data=image_data,
            ocr_model=ocr_model,
            correction_model=correction_model,
            rag_model=rag_model,
            llm_model=llm_model,
            ocr_text=pipeline_result.get("ocr_text", ""),
            corrected_text=pipeline_result.get("corrected_text", ""),
            rag_context=pipeline_result.get("rag_context", []),
            llm_response=pipeline_result.get("llm_response", ""),
            prompt=prompt,
            final_prompt=pipeline_result.get("final_prompt"),
        )
        return translation_id
    except Exception as e:
        _logger.error(f"Error saving translation: {e}")
        return None
