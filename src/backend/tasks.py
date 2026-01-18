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

        # Track completed results with thread-safe structure
        completed_results = []
        processing_files = set()
        is_cancelled = False

        def check_if_cancelled() -> bool:
            """Check if job has been marked for cancellation."""
            with get_session() as session:
                job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
                return job.status in ("cancelling", "cancelled") if job else True

        async def process_single_file(idx: int, file_info: dict):
            """Process a single file and update progress."""
            nonlocal completed_results, is_cancelled
            
            # Check for cancellation before starting this file
            if check_if_cancelled():
                is_cancelled = True
                return None
            
            filename = file_info.get("filename", f"image_{idx}.png")
            content_b64 = file_info.get("content_b64")
            
            if not content_b64:
                return None
            
            # Mark as processing
            processing_files.add(filename)
            update_job_progress(job_id, completed_results, processing_files, len(files))
            
            image_bytes = base64.b64decode(content_b64)
            
            # Initialize and run pipeline
            pipeline = Pipeline.from_model_ids(
                ocr_model=ocr_model,
                correction_model=correction_model,
                rag_model=rag_model,
                llm_model=llm_model,
                api_keys=api_keys,
                ocr_model_variant=ocr_variant,
                llm_model_variant=llm_variant
            )
            
            pipeline_result = await pipeline.run(image_input=image_bytes, prompt=prompt)
            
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
            
            # Mark as completed
            processing_files.discard(filename)
            result = {
                "filename": filename,
                "translation_id": translation_id,
                "status": "completed"
            }
            completed_results.append(result)
            update_job_progress(job_id, completed_results, processing_files, len(files))
            
            return result

        def update_job_progress(job_id: str, completed: list, processing: set, total: int):
            """Update job progress in database."""
            with get_session() as session:
                job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
                if job:
                    job.result_json = {
                        "items": completed,
                        "progress": {
                            "current": len(completed),
                            "total": total,
                            "processing_files": list(processing)
                        }
                    }
                    job.updated_at = datetime.utcnow()
                    session.commit()

        # Process all files concurrently with bounded concurrency (window size = 5)
        CONCURRENCY_LIMIT = 5
        
        async def process_all():
            semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
            
            async def process_with_limit(idx: int, file_info: dict):
                # Check cancellation before acquiring semaphore (don't wait if cancelled)
                if check_if_cancelled():
                    return None
                async with semaphore:
                    return await process_single_file(idx, file_info)
            
            tasks = [process_with_limit(idx, f) for idx, f in enumerate(files)]
            return await asyncio.gather(*tasks, return_exceptions=True)
        
        all_results = asyncio.run(process_all())
        
        # Filter out None results and exceptions
        results = [r for r in all_results if r is not None and not isinstance(r, Exception)]

        # Update Job status - but preserve "cancelled" if already set by user
        final_status = "completed"
        with get_session() as session:
            job = session.query(Job).filter(Job.id == uuid.UUID(job_id)).first()
            if job:
                # If already cancelled by user, keep that status
                if job.status == "cancelled":
                    final_status = "cancelled"
                    logger.info(f"Job {job_id} was cancelled by user. {len(results)} files completed before cancellation.")
                elif is_cancelled or job.status == "cancelling":
                    job.status = "cancelled"
                    final_status = "cancelled"
                    logger.info(f"Job {job_id} was cancelled. {len(results)} files completed before cancellation.")
                else:
                    job.status = "completed"
                    final_status = "completed"
                    logger.info(f"Job {job_id} completed successfully with {len(results)} files.")
                job.result_json = {"items": results, "progress": {"current": len(results), "total": len(files), "processing_files": []}}
                job.updated_at = datetime.utcnow()
                session.commit()
                
        return {"status": final_status, "results": results}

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
        doc_embedding_model = "models/gemini-embedding-001" # Default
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
                # Use collection's model or default
                if doc.collection.embedding_model:
                     doc_embedding_model = doc.collection.embedding_model
                user_id = str(doc.collection.user_id) if doc.collection.user_id else None
        
        if not doc_chroma_col:
             logger.error(f"Document {document_id} has no associated collection or chroma name")
             return {"status": "failed", "error": "Missing collection info"}

        # Get API key for embedding service
        # Try to get user's API key, otherwise use environment variable
        api_key = None
        if user_id:
            try:
                from db.api_keys import get_active_api_key
                api_key_record = get_active_api_key(user_id, "gemini")
                if api_key_record:
                    api_key = api_key_record.get("api_key")
            except Exception as e:
                logger.warning(f"Could not get user API key: {e}")
        
        if not api_key:
            api_key = os.getenv("GEMINI_API_KEY")
        
        if not api_key:
            raise ValueError("No API key available for embedding service")

        # Extract text from file
        text = extract_text_from_file(file_path, doc_file_type)
        if not text or not text.strip():
            logger.warning(f"Document {document_id} has no extractable text")
            update_document_status(document_id, "complete", chunk_ids=[], chunk_count=0)
            return {"status": "complete", "chunk_count": 0}
        
        # Chunk the text
        chunks = chunk_text(text)
        if not chunks:
            logger.warning(f"Document {document_id} produced no chunks")
            update_document_status(document_id, "complete", chunk_ids=[], chunk_count=0)
            return {"status": "complete", "chunk_count": 0}
        
        logger.info(f"Document {document_id}: extracted {len(chunks)} chunks from {len(text)} chars")
        
        # Get embedding service
        embedding_service = get_embedding_service(api_key=api_key, model_name=doc_embedding_model)
        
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

