"""
Celery background tasks for Interpres.
"""
import asyncio
import logging
import base64
from dotenv import load_dotenv
load_dotenv()  # Load .env file BEFORE importing db stuff
import uuid
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
from celery import shared_task
from celery_config import celery_app

# Import DB and Models
from db.base import get_session
from db.models import Job, Translation
from db.translations import save_translation
from pipeline import Pipeline

logger = logging.getLogger(__name__)

async def run_pipeline_async(
    image_data: bytes,
    original_name: str,
    prompt: str,
    ocr_model: str,
    correction_model: str,
    rag_model: str,
    llm_model: str,
    api_keys: Optional[Dict[str, str]],
    ocr_variant: Optional[str] = None,
    llm_variant: Optional[str] = None
) -> Dict[str, Any]:
    """Helper to run the pipeline asynchronously."""
    
    # Initialize pipeline with specified models
    pipeline = Pipeline.from_model_ids(
        ocr_model=ocr_model,
        correction_model=correction_model,
        rag_model=rag_model,
        llm_model=llm_model,
        api_keys=api_keys,
        ocr_model_variant=ocr_variant,
        llm_model_variant=llm_variant
    )
    
    # Run pipeline (non-streaming for background tasks)
    result = await pipeline.run(image_input=image_data, prompt=prompt)
    return result

@celery_app.task(bind=True, name="process_batch_task")
def process_batch_task(
    self,
    job_id: str,
    user_id: str,
    files: List[Dict[str, Any]], # List of {filename: str, content_b64: str}
    prompt: str,
    pipeline_config: Dict[str, Any]
):
    """
    Process a batch of images using the pipeline.
    """
    logger.info(f"Starting batch job {job_id} for user {user_id} with {len(files)} files.")
    
    # Update job status to 'processing'
    with get_session() as session:
        job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
        if job:
            job.status = "processing"
            session.commit()
    
    results = []
    
    try:
        # Extract config
        ocr_model = pipeline_config.get("ocr_model", "paddleocr")
        correction_model = pipeline_config.get("correction_model", "skip")
        rag_model = pipeline_config.get("rag_model", "chromadb")
        llm_model = pipeline_config.get("llm_model", "local-llm")
        api_keys = pipeline_config.get("api_keys", {})
        ocr_variant = pipeline_config.get("ocr_model_variant")
        llm_variant = pipeline_config.get("llm_model_variant")

        # Process each file
        for idx, file_info in enumerate(files):
            filename = file_info.get("filename", f"image_{idx}.png")
            content_b64 = file_info.get("content_b64")
            
            if not content_b64:
                continue
            
            image_bytes = base64.b64decode(content_b64)
            
            # Run pipeline sync wrapper
            # Since Celery is sync, and pipeline is async, we use asyncio.run
            # Note: For efficiency in production with many workers, using an async worker
            # like gevent or uvloop is better, but asyncio.run is fine for simple tasks per process.
            pipeline_result = asyncio.run(
                run_pipeline_async(
                    image_bytes,
                    filename,
                    prompt,
                    ocr_model,
                    correction_model,
                    rag_model,
                    llm_model,
                    api_keys,
                    ocr_variant,
                    llm_variant
                )
            )
            
            # Save Translation to DB
            # Save Translation to DB
            from services.results import save_pipeline_result
            
            translation_id = save_pipeline_result(
                user_id=user_id,
                image_name=filename,
                image_data=image_bytes,
                pipeline_result=pipeline_result,
                prompt=prompt,
                ocr_model=ocr_variant or ocr_model,
                correction_model=correction_model,
                llm_model=llm_variant or llm_model
            )
            
            results.append({
                "filename": filename,
                "translation_id": translation_id,
                "status": "completed"
            })
            
            # Update progress (optional, could store in redis)
            self.update_state(state='PROGRESS', meta={'current': idx + 1, 'total': len(files)})

        # Update Job status to 'completed'
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "completed"
                job.result_json = {"items": results}
                job.updated_at = datetime.utcnow()
                session.commit()
                
        logger.info(f"Job {job_id} completed successfully.")
        return {"status": "completed", "results": results}

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}")
        # Update Job status to 'failed'
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                job.status = "failed"
                job.result_json = {"error": str(e)}
                job.updated_at = datetime.utcnow()
                session.commit()
        raise e


# ============================================================================
# Document Embedding Task (Knowledge Base)
# ============================================================================

def extract_text_from_file(file_path: str, file_type: str) -> str:
    """Extract text content from a file based on its type."""
    if file_type in ("txt", "md"):
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    
    elif file_type == "pdf":
        try:
            import pypdf
            text_parts = []
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("pypdf not installed. Falling back to basic text extraction.")
            # Fallback: try to read as text
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
            except:
                return ""
    
    return ""


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> List[Dict[str, Any]]:
    """
    Split text into overlapping chunks for embedding.
    
    Returns list of dicts with 'text' and 'start_char' keys.
    """
    if not text or not text.strip():
        return []
    
    chunks = []
    start = 0
    text_len = len(text)
    
    while start < text_len:
        end = start + chunk_size
        
        # Try to break at sentence/paragraph boundaries
        if end < text_len:
            # Look for good break points
            for sep in ["\n\n", "\n", ". ", "? ", "! "]:
                last_break = text.rfind(sep, start, end)
                if last_break > start + chunk_size // 2:
                    end = last_break + len(sep)
                    break
        
        chunk_text = text[start:end].strip()
        if chunk_text:
            chunks.append({
                "text": chunk_text,
                "start_char": start
            })
        
        # Move start with overlap
        start = end - overlap if end < text_len else text_len
    
    return chunks


@celery_app.task(bind=True, name="embed_document_task")
def embed_document_task(self, document_id: str, file_path: str):
    """
    Process a document: extract text → chunk → embed → store in ChromaDB.
    
    Args:
        document_id: UUID of the CollectionDocument record
        file_path: Path to the uploaded file
    """
    import chromadb
    import uuid
    from db.base import get_session
    from db.models import CollectionDocument
    from db.collections import update_document_status
    from services.embeddings import get_embedding_service
    
    logger.info(f"Starting document embedding task for document {document_id}")
    
    try:
        # Get document info (extract needed data immediately to avoid detached instance errors)
        doc_file_type = None
        doc_filename = None
        doc_chroma_col = None
        user_id = None
        
        with get_session() as session:
            doc = session.query(CollectionDocument).filter(CollectionDocument.id == uuid.UUID(document_id)).first()
            if not doc:
                logger.error(f"Document {document_id} not found")
                return {"status": "failed", "error": "Document not found"}
            
            # Access attributes while session is open
            doc_file_type = doc.file_type
            doc_filename = doc.filename
            
            # Force load collection
            if doc.collection:
                doc_chroma_col = doc.collection.chroma_collection_name
                user_id = str(doc.collection.user_id) if doc.collection.user_id else None
        
        if not doc_chroma_col:
             logger.error(f"Document {document_id} has no associated collection or chroma name")
             return {"status": "failed", "error": "Missing collection info"}

        # Get User's API Key if user_id exists
        api_key = None
        if user_id:
             try:
                # Need to use a session for this dependency helper
                with get_session() as session:
                    # Manually decrypt keys
                    from db.models import User, ApiKey
                    from db.base import get_fernet
                    user = session.query(User).filter(User.id == user_id).first()
                    
                    if user and user.api_keys:
                        # Find the Gemini key provider
                        gemini_key_record = next(
                            (k for k in user.api_keys if k.provider == "gemini" and k.is_active), 
                            None
                        )
                        
                        if gemini_key_record:
                            try:
                                fernet = get_fernet()
                                api_key = fernet.decrypt(gemini_key_record.encrypted_key.encode()).decode()
                            except Exception as decrypt_err:
                                logger.error(f"Failed to decrypt key: {repr(decrypt_err)}")
                        else:
                             logger.warning(f"No active Gemini key found for user {user_id}")
                    else:
                        logger.warning(f"User {user_id} not found or has no keys")
             except Exception as e:
                logger.warning(f"Failed to retrieve user API key: {e}")
        else:
             logger.warning("No user_id found for collection, defaulting to system key")

        # Update status to processing
        update_document_status(document_id, "processing")
        
        # Extract text
        text = extract_text_from_file(file_path, doc_file_type)
        
        if not text or not text.strip():
            update_document_status(
                document_id, "failed", 
                error_message="No text could be extracted from the file"
            )
            return {"status": "failed", "error": "No text extracted"}
        
        # Chunk text
        chunks = chunk_text(text, chunk_size=2000, overlap=100)
        
        if not chunks:
            update_document_status(
                document_id, "failed",
                error_message="No chunks could be created from the text"
            )
            return {"status": "failed", "error": "No chunks created"}
        
        logger.info(f"Document {document_id}: Extracted {len(chunks)} chunks")
        
        # Get embedding service
        embedding_service = get_embedding_service(api_key=api_key)
        
        # Generate embeddings for all chunks
        chunk_texts = [c["text"] for c in chunks]
        embeddings = embedding_service.embed_documents(chunk_texts)
        
        # Get or create ChromaDB collection
        chroma_collection_name = doc_chroma_col
        client = chromadb.PersistentClient(path="./data/chroma_db")
        
        # Use get_or_create_collection to handle both cases automatically
        collection = client.get_or_create_collection(
            name=chroma_collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        # Generate chunk IDs
        chunk_ids = [f"{document_id}_{i}" for i in range(len(chunks))]
        
        # Store in ChromaDB
        collection.add(
            ids=chunk_ids,
            embeddings=embeddings,
            documents=chunk_texts,
            metadatas=[
                {
                    "source": doc_filename,
                    "document_id": document_id,
                    "chunk_index": i,
                    "start_char": chunks[i]["start_char"]
                }
                for i in range(len(chunks))
            ]
        )
        
        # Update document status to complete
        update_document_status(
            document_id, "complete",
            chunk_ids=chunk_ids,
            chunk_count=len(chunks)
        )
        
        # Clean up temp file
        if os.path.exists(file_path):
            os.remove(file_path)
        
        logger.info(f"Document {document_id} embedded successfully: {len(chunks)} chunks")
        return {"status": "complete", "chunk_count": len(chunks)}
        
    except Exception as e:
        logger.error(f"Document {document_id} embedding failed: {e}")
        update_document_status(document_id, "failed", error_message=str(e))
        
        # Clean up temp file on error too
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass
        
        raise

