"""
Service for saving pipeline results to the database.
Ensures consistency between streaming and batch processing.
"""
from typing import Optional, Dict, Any
from db.translations import save_translation

def save_pipeline_result(
    user_id: str,
    image_name: str,
    image_data: bytes,
    pipeline_result: Dict[str, Any],
    prompt: str,
    ocr_model: str,
    correction_model: str,
    llm_model: str,
    rag_model: str = "chromadb" # Keep for completeness if needed in DB later
) -> Optional[str]:
    """
    Save pipeline result to database using a unified schema.
    
    Args:
        user_id: The ID of the user.
        image_name: Original filename.
        image_data: Bytese of the image.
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
            final_prompt=pipeline_result.get("final_prompt") # Crucial fix: Ensure this is passed
        )
        return translation_id
    except Exception as e:
        print(f"Error saving translation: {e}")
        return None
