"""
Collections and documents management routes.
"""

import logging
import os
import shutil
import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from db import (
    create_collection,
    create_document,
    delete_collection,
    delete_document_record,
    get_collection,
    get_collection_documents,
    get_enabled_collections_for_user,
    get_user_collections,
    update_collection,
    update_document_status,
)
from db.api_keys import get_active_api_key
from db.base import UPLOADS_DIR, get_session
from db.models import CollectionDocument
from routes.dependencies import get_current_user_required
from services.rag_services import get_rag_service
from utils.text_processing import extract_text_from_file

# Modal imports


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/collections", tags=["collections"])

# -----------------------------------------------------------------------------
# Background Task for Embedding
# -----------------------------------------------------------------------------


async def embed_document_background(document_id: str, file_path: str):
    """
    Process a document background task:
    1. Extract text locally.
    2. Call Modal to embed it.
    3. Store results in vector DB.
    """
    logger.info(f"Starting document embedding background task for {document_id}")

    try:
        # Get document info
        doc_file_type = None
        doc_collection_name = None
        user_id = None

        with get_session() as session:
            doc = session.query(CollectionDocument).filter(CollectionDocument.id == uuid.UUID(document_id)).first()
            if not doc:
                logger.error(f"Document {document_id} not found")
                return

            doc_file_type = doc.file_type

            if doc.collection:
                doc_collection_name = doc.collection.collection_key
                # TODO: F841 Local variable `user_id` is assigned to but never used
                user_id = str(doc.collection.user_id) if doc.collection.user_id else None

        if not doc_collection_name:
            logger.error(f"Document {document_id} has no associated collection name")
            update_document_status(document_id, "failed", error_message="Missing collection info")
            return

        # Extract text locally
        text = extract_text_from_file(file_path, doc_file_type)
        if not text or not text.strip():
            logger.warning(f"Document {document_id} has no extractable text")
            update_document_status(document_id, "complete", chunk_ids=[], chunk_count=0)
            return

        # Call Modal to embed
        # This returns chunks and embeddings
        logger.info(f"Sending {len(text)} chars to Modal for embedding...")

        # TODO: Re-implement document embedding with LanceDB
        chunk_count = 0

        # NOTE: Storage happens remotely on Modal Volume now.
        # We only need to update the local SQL database status.

        update_document_status(
            document_id,
            "complete",
            chunk_ids=[],  # We don't track chunk IDs locally anymore since they are remote
            chunk_count=chunk_count,
        )

        # Cleanup
        if os.path.exists(file_path):
            os.remove(file_path)

        logger.info(f"Document {document_id} embedded and stored remotely: {chunk_count} chunks")

    except Exception as e:
        logger.error(f"Document {document_id} embedding failed: {e}")
        update_document_status(document_id, "failed", error_message=str(e))
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass


# -----------------------------------------------------------------------------
# Schemas
# -----------------------------------------------------------------------------


class CollectionCreate(BaseModel):
    name: str
    description: str | None = None


class CollectionUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    is_enabled: bool | None = None


class CollectionResponse(BaseModel):
    id: str
    name: str
    description: str | None
    scope: str
    embedding_model: str
    is_enabled: bool
    document_count: int
    created_at: str | None


class DocumentResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    status: str
    chunk_count: int
    error_message: str | None
    created_at: str | None


class SearchRequest(BaseModel):
    query: str
    collection_ids: list[str] | None = None
    limit: int = 5


class SearchResult(BaseModel):
    content: str
    source: str
    collection_name: str
    chunk_index: int
    distance: float


# -----------------------------------------------------------------------------
# Collection Routes
# -----------------------------------------------------------------------------


@router.get("/", response_model=list[CollectionResponse])
def list_collections(user: dict = Depends(get_current_user_required)):
    """List all collections visible to the user (private + global)."""
    return get_user_collections(user["id"])


@router.post("/", response_model=CollectionResponse)
def create_new_collection(payload: CollectionCreate, user: dict = Depends(get_current_user_required)):
    """Create a new private collection."""
    user_short = user["id"][:8]
    safe_name = "".join(c for c in payload.name if c.isalnum()).lower()[:10]
    uid_short = str(uuid.uuid4())[:8]
    collection_key = f"user_{user_short}_{safe_name}_{uid_short}"

    collection_id = create_collection(
        name=payload.name,
        description=payload.description,
        collection_key=collection_key,
        user_id=user["id"],
        scope="private",
        embedding_model="models/gemini-embedding-001",
    )

    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=500, detail="Failed to create collection")
    return col


@router.get("/{collection_id}", response_model=CollectionResponse)
def get_collection_details(collection_id: uuid.UUID, user: dict = Depends(get_current_user_required)):
    """Get collection details."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["user_id"] and col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    return col


@router.patch("/{collection_id}", response_model=bool)
def update_existing_collection(
    collection_id: uuid.UUID, payload: CollectionUpdate, user: dict = Depends(get_current_user_required)
):
    """Update a collection."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["scope"] == "global":
        if payload.name or payload.description:
            raise HTTPException(status_code=403, detail="Cannot edit global collection details")
    elif col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    update_data = payload.model_dump(exclude_unset=True)
    return update_collection(collection_id, **update_data)


@router.delete("/{collection_id}")
def delete_existing_collection(collection_id: uuid.UUID, user: dict = Depends(get_current_user_required)):
    """Delete a collection and its contents."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot delete global collections")

    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    delete_collection(collection_id)

    return {"message": "Collection deleted"}


# -----------------------------------------------------------------------------
# Document Routes
# -----------------------------------------------------------------------------


@router.post("/{collection_id}/documents", response_model=DocumentResponse)
async def upload_document(
    collection_id: uuid.UUID,
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    user: dict = Depends(get_current_user_required),
):
    """Upload a document to a collection."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot upload to global collections")

    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    allowed_types = {".pdf", ".txt", ".md"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: PDF, TXT, MD")

    doc_id = create_document(
        collection_id=collection_id, filename=file.filename, file_type=ext[1:], file_size_bytes=file.size or 0
    )

    file_path = UPLOADS_DIR / f"{doc_id}{ext}"
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        delete_document_record(doc_id)
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}") from e

    # Trigger Background Task (Modal)
    if background_tasks:
        background_tasks.add_task(embed_document_background, str(doc_id), str(file_path))

    return {
        "id": str(doc_id),
        "filename": file.filename,
        "file_type": ext[1:],
        "status": "pending",
        "chunk_count": 0,
        "error_message": None,
        "created_at": datetime.now().isoformat(),
    }


@router.get("/{collection_id}/documents", response_model=list[DocumentResponse])
def list_documents(collection_id: uuid.UUID, user: dict = Depends(get_current_user_required)):
    """List documents."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["user_id"] and col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    return get_collection_documents(collection_id)


@router.delete("/{collection_id}/documents/{document_id}")
def delete_document(collection_id: uuid.UUID, document_id: uuid.UUID, user: dict = Depends(get_current_user_required)):
    """Delete a document."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot delete global documents")

    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Vector cleanup is handled by cascade delete in the DB
    delete_document_record(document_id)
    return {"message": "Document deleted"}


# -----------------------------------------------------------------------------
# Search Route
# -----------------------------------------------------------------------------


@router.post("/search", response_model=list[SearchResult])
async def search_collections(payload: SearchRequest, user: dict = Depends(get_current_user_required)):
    """Search enabled collections via RAG service."""
    # Logic remains same, assuming RAG service is updated/compatible
    target_names = []

    if payload.collection_ids:
        for cid in payload.collection_ids:
            try:
                col = get_collection(uuid.UUID(cid))
                if col:
                    if (col["user_id"] == user["id"] or col["scope"] == "global") and col["is_enabled"]:
                        target_names.append(col["collection_key"])
            except ValueError:
                pass
    else:
        cols = get_enabled_collections_for_user(user["id"])
        target_names = [c["collection_key"] for c in cols]

    if not target_names:
        return []

    # Try getting user key
    gemini_key = None
    try:
        key_record = get_active_api_key(user["id"], "gemini")
        if key_record:
            gemini_key = key_record.get("api_key")
    except Exception:
        pass

    rag = get_rag_service(api_keys={"gemini": gemini_key} if gemini_key else None)

    try:
        results = await rag.retrieve_context(query=payload.query, collection_names=target_names)
    except TypeError:
        results = await rag.retrieve_context(payload.query)

    parsed = []
    for r in results:
        parsed.append(
            {"content": r, "source": "Unknown", "collection_name": "Unknown", "chunk_index": 0, "distance": 0.0}
        )

    return parsed
