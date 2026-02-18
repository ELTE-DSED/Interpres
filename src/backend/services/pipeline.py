"""
Pipeline service — orchestrates OCR → Correction → RAG → LLM
and persists results to the database.
"""

import asyncio
import json
import logging
from typing import Any

from db.translations import save_translation

from .correction_services import get_correction_service
from .interfaces import CorrectionInterface, LLMInterface, OCRInterface, RAGInterface
from .llm_services import get_llm_service
from .ocr_services import get_ocr_service
from .rag_services import get_rag_service
from .skip_service import SkipService

_logger = logging.getLogger(__name__)


class Pipeline:
    def __init__(
        self,
        ocr: OCRInterface = None,
        correction: CorrectionInterface = None,
        rag: RAGInterface = None,
        llm: LLMInterface = None,
    ):
        self.ocr = ocr or SkipService()
        self.correction = correction or SkipService()
        self.rag = rag or SkipService()
        self.llm = llm or SkipService()

    @classmethod
    def from_model_ids(
        cls,
        ocr_model: str = "skip",
        correction_model: str = "skip",
        rag_model: str = "skip",
        llm_model: str = "skip",
        api_keys: dict[str, str] | None = None,
        ocr_model_variant: str | None = None,
        correction_model_variant: str | None = None,
        llm_model_variant: str | None = None,
    ) -> "Pipeline":
        """Create pipeline with specified model IDs, optional API keys, and model variants."""
        return cls(
            ocr=get_ocr_service(
                ocr_model, 
                model_variant=ocr_model_varian
            ),
            correction=get_correction_service(
                correction_model, 
                model_variant=correction_model_variant
            ),
            rag=get_rag_service(rag_model),
            llm=get_llm_service(
                llm_model, 
                api_keys=api_keys, 
                model_variant=llm_model_variant
            ),
        )

    async def run(self, image_input: bytes, prompt: str, collection_names: list[str] | None = None) -> dict[str, Any]:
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

    async def run_streaming(self, image_input: bytes, prompt: str, collection_names: list[str] | None = None):
        """
        Runs the full pipeline with streaming status updates.
        Yields status events as dict: {"stage": str, "status": str, "result"?: Any}
        Also yields chunk events for streaming text: {"stage": "<stage>_chunk", "chunk": str}
        """

        # Helper to yield text in word chunks for typewriter effect
        def stream_text(text: str):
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

        is_skip_ocr = isinstance(self.ocr, SkipService)
        is_skip_correction = isinstance(self.correction, SkipService)
        is_skip_rag = isinstance(self.rag, SkipService)
        is_skip_llm = isinstance(self.llm, SkipService)

        try:
            # Step 1: OCR → list[str]
            if is_skip_ocr:
                yield {"stage": "ocr", "status": "skipped", "result": "(Skipped)"}
                ocr_lines = []
                ocr_text = ""
            else:
                yield {"stage": "ocr", "status": "running"}
                ocr_lines = await self.ocr.process_image(image_input)

                error = has_error(ocr_lines)
                if error:
                    yield {"stage": "ocr", "status": "failed", "result": error}
                    return

                ocr_text = " ".join(ocr_lines)

                # Stream OCR result word by word with delay
                for chunk in stream_text(ocr_text):
                    yield {"stage": "ocr_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)
                yield {"stage": "ocr", "status": "completed", "result": ocr_text}
                _logger.info("[OCR] %s", ocr_text[:300])

            # Step 2: Correction → list[str] (per-line)
            if is_skip_correction:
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
                for chunk in stream_text(corrected_text):
                    yield {"stage": "correction_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)
                yield {"stage": "correction", "status": "completed", "result": corrected_text}
                _logger.info("[CORRECTION] %s", corrected_text[:300])

            # Step 3: Multi-query RAG (OCR + corrected text to maximize recall)
            if is_skip_rag:
                yield {"stage": "rag", "status": "skipped", "result": ["(Skipped)"]}
                rag_results = []
                context_docs = []
            else:
                yield {"stage": "rag", "status": "running"}

                rag_queries = [ocr_text]
                if is_skip_correction:
                    rag_queries.append(corrected_text)

                # Use structured retrieval (multi-query + table-tagged)
                rag_results = await asyncio.wait_for(
                    self.rag.retrieve_structured(rag_queries, collection_names=collection_names),
                    timeout=60,
                )
                context_docs = [f"**[Source: {r['source']}]** {r['text']}" for r in rag_results]

                # Stream RAG context with delay
                if context_docs:
                    rag_text = "\n\n".join(context_docs)
                    for chunk in stream_text(rag_text):
                        yield {"stage": "rag_chunk", "chunk": chunk}
                        await asyncio.sleep(0.015)
                yield {"stage": "rag", "status": "completed", "result": context_docs}
                _logger.info("[RAG] %d sources retrieved", len(context_docs))
                for i, doc in enumerate(context_docs[:3]):
                    _logger.info("[RAG]   %d: %s", i + 1, doc[:150])

            # Step 4: LLM with structured prompt
            if is_skip_llm:
                yield {
                    "stage": "llm",
                    "status": "skipped",
                    "result": {
                        "translation": "(Skipped)",
                        "note": "",
                    },
                }
                translation = "(Skipped)"
                note = ""
                full_prompt = ""
                llm_response = ""
            else:
                yield {"stage": "llm", "status": "running"}

                prompt_parts = [prompt]

                # Build structured context from tagged results
                if rag_results:
                    dict_hits = [r for r in rag_results if r["table"] == "latin_dictionary"]
                    text_hits = [r for r in rag_results if r["table"] != "latin_dictionary"]

                    if dict_hits:
                        entries = "\n".join(f"- {r['text']}" for r in dict_hits)
                        prompt_parts.append(f"## Dictionary Matches (high reliability)\n{entries}")

                    if text_hits:
                        entries = "\n".join(f"- [{r['source']}] {r['text']}" for r in text_hits)
                        prompt_parts.append(f"## Parallel Text Matches (reference only)\n{entries}")
                elif context_docs:
                    context_text = "\n\n".join([f"{i}. {doc}" for i, doc in enumerate(context_docs, 1)])
                    prompt_parts.append(f"## Reference Materials\n{context_text}")

                # Always include raw OCR output
                prompt_parts.append(f"## OCR Text (raw, may contain errors)\n{ocr_text}")

                # Include corrected text separately if correction was applied
                if corrected_text != ocr_text:
                    prompt_parts.append(f"## Corrected Text (model-generated, may hallucinate)\n{corrected_text}")

                full_prompt = "\n\n".join(prompt_parts)

                # Collect full LLM response silently (it's JSON, not user-facing)
                llm_response = ""
                async for chunk in self.llm.generate_response(full_prompt, image_input=image_input):
                    if chunk.startswith("[") and ("Error]" in chunk or "Error:" in chunk):
                        yield {"stage": "llm", "status": "failed", "result": chunk}
                        return
                    llm_response += chunk

                # Parse structured JSON response
                try:
                    parsed = json.loads(llm_response)
                    translation = parsed.get("translation", llm_response)
                    note = parsed.get("note", "")
                except (json.JSONDecodeError, TypeError):
                    # Fallback: treat entire response as translation
                    translation = llm_response
                    note = ""

                _logger.info("[LLM] raw json: %s", llm_response[:500])
                _logger.info("[LLM] translation: %s", translation[:300])
                _logger.info("[LLM] note: %s", note[:200] if note else "(none)")

                # Fake-stream the parsed translation text to frontend
                for chunk in stream_text(translation):
                    yield {"stage": "llm_chunk", "chunk": chunk}
                    await asyncio.sleep(0.015)

                yield {
                    "stage": "llm",
                    "status": "completed",
                    "result": {
                        "translation": translation,
                        "note": note,
                    },
                }

            # Done event with full pipeline output
            yield {
                "stage": "done",
                "status": "completed",
                "result": {
                    "ocr_text": ocr_text,
                    "corrected_text": corrected_text,
                    "rag_context": context_docs,
                    "translation": translation,
                    "note": note,
                    "llm_response_raw": llm_response,
                    "final_prompt": full_prompt,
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
    rag_model: str,
) -> str | None:
    """
    Save pipeline result to database using a unified schema.

    Args:
        user_id: The ID of the user.
        image_name: Original filename.
        image_data: Bytes of the image.
        pipeline_result: Dictionary containing 'ocr_text', 'corrected_text',
                         'rag_context', 'translation', 'note', 'final_prompt'.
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
            llm_response=pipeline_result.get("translation", ""),
            prompt=prompt,
            final_prompt=pipeline_result.get("final_prompt"),
            note=pipeline_result.get("note", ""),
        )
        return translation_id
    except Exception as e:
        _logger.error(f"Error saving translation: {e}")
        return None
