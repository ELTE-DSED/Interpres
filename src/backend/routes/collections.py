"""
Collections and documents management routes.
"""

import logging
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path

import lancedb
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from src.backend.db import (
    create_collection,
    create_document,
    delete_collection,
    delete_document_record,
    get_collection,
    get_collection_documents,
    get_document_details,
    get_enabled_collections_for_user,
    get_user_collections,
    update_collection,
    update_document_status,
)
from src.backend.db.base import UPLOADS_PATH, get_session
from src.backend.db.models import CollectionDocument
from src.backend.routes.dependencies import get_current_user_required
from src.backend.services.rag_services import EmbeddingService
from src.backend.utils.text_processing import chunk_text, extract_text_from_file

logger = logging.getLogger(__name__)

BATCH_SIZE = 64
LANCEDB_PATH = os.environ.get(
    "LANCEDB_PATH",
    str(Path(__file__).resolve().parent.parent.parent.parent / "lancedb_data"),
)

router = APIRouter(prefix="/api/collections", tags=["collections"])

# -----------------------------------------------------------------------------
# Background Task for Embedding
# -----------------------------------------------------------------------------


async def embed_document_background(document_id: str, file_path: str):
    """
    Background task: extract text → chunk → embed via Modal → store in LanceDB.
    Each collection gets its own LanceDB table (named by collection_key).
    """
    logger.info(f"Starting embedding for document {document_id}")

    try:
        # --- 1. Load document metadata from DB ---
        doc_file_type = None
        collection_key = None
        doc_filename = None

        with get_session() as session:
            doc = session.query(CollectionDocument).filter(CollectionDocument.id == uuid.UUID(document_id)).first()
            if not doc:
                logger.error(f"Document {document_id} not found")
                return
            doc_file_type = doc.file_type
            doc_filename = doc.filename
            if doc.collection:
                collection_key = doc.collection.collection_key

        if not collection_key:
            update_document_status(document_id, "failed", error_message="Missing collection info")
            return

        update_document_status(document_id, "processing")

        # --- 2. Extract text ---
        text = extract_text_from_file(file_path, doc_file_type)
        if not text or not text.strip():
            logger.warning(f"Document {document_id} has no extractable text")
            update_document_status(
                document_id,
                "failed",
                chunk_ids=[],
                chunk_count=0,
                error_message="No extractable text found. If this is a scanned PDF, please convert it to text first.",
            )
            return

        # --- 3. Chunk text ---
        chunks = chunk_text(text, chunk_size=500, overlap=100)
        if not chunks:
            update_document_status(
                document_id,
                "failed",
                chunk_ids=[],
                chunk_count=0,
                error_message="Text was extracted but could not be split into chunks.",
            )
            return

        logger.info(f"Document {document_id}: {len(text)} chars → {len(chunks)} chunks")

        # --- 4. Embed via Modal in batches ---
        all_records = []
        chunk_texts = [c["text"] for c in chunks]

        for batch_start in range(0, len(chunk_texts), BATCH_SIZE):
            batch = chunk_texts[batch_start : batch_start + BATCH_SIZE]
            embeddings = await EmbeddingService().embed(texts=batch)

            for j, emb in enumerate(embeddings):
                idx = batch_start + j
                all_records.append(
                    {
                        "id": f"{document_id}_{idx}",
                        "vector": emb,
                        "text": chunk_texts[idx],
                        "source": doc_filename or "uploaded",
                        "document_id": document_id,
                        "chunk_index": idx,
                    }
                )

        # --- 5. Store in per-collection LanceDB table ---
        db = lancedb.connect(LANCEDB_PATH)

        if collection_key in db.table_names():
            db.open_table(collection_key).add(all_records)
        else:
            db.create_table(collection_key, data=all_records)

        chunk_ids = [r["id"] for r in all_records]
        update_document_status(
            document_id,
            "complete",
            chunk_ids=chunk_ids,
            chunk_count=len(all_records),
        )

        logger.info(f"Document {document_id}: {len(all_records)} chunks embedded and stored")

    except Exception as e:
        logger.error(f"Document {document_id} embedding failed: {e}", exc_info=True)
        update_document_status(document_id, "failed", error_message=str(e))
    finally:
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
    collection_key: str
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
    # Stricter sanitization: only ASCII letters and numbers to satisfy LanceDB table name requirements
    safe_name = "".join(c for c in payload.name if c.isascii() and c.isalnum()).lower()[:10]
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
    """Delete a collection, its documents, and the LanceDB table."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")

    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot delete global collections")

    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Delete from Postgres first, then clean up LanceDB
    collection_key = delete_collection(collection_id)
    if collection_key:
        try:
            db = lancedb.connect(LANCEDB_PATH)
            if collection_key in db.table_names():
                db.drop_table(collection_key)
                logger.info(f"Dropped LanceDB table '{collection_key}'")
        except Exception as e:
            logger.warning(f"Failed to drop LanceDB table '{collection_key}': {e}")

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

    file_path = UPLOADS_PATH / f"{doc_id}{ext}"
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

    # Get chunk IDs before deleting the DB record
    doc = get_document_details(document_id)
    collection_key = col.get("collection_key")
    chunk_ids_to_delete = doc.get("chunk_ids") if doc else None

    # Delete from DB first
    delete_document_record(document_id)

    # Then, clean up vectors from LanceDB
    if chunk_ids_to_delete and collection_key:
        try:
            db = lancedb.connect(LANCEDB_PATH)
            if collection_key in db.table_names():
                table = db.open_table(collection_key)
                id_list_str = ", ".join([f"'{cid}'" for cid in chunk_ids_to_delete])
                if id_list_str:
                    table.delete(f"id IN ({id_list_str})")
                    logger.info(f"Deleted {len(chunk_ids_to_delete)} vectors from '{collection_key}'.")
        except Exception as e:
            logger.warning(f"Failed to delete vectors for document {document_id}: {e}")
    return {"message": "Document deleted"}


# -----------------------------------------------------------------------------
# Search Route
# -----------------------------------------------------------------------------


@router.post("/search", response_model=list[SearchResult])
async def search_collections(payload: SearchRequest, user: dict = Depends(get_current_user_required)):
    """Search enabled collections by embedding query and searching per-collection LanceDB tables."""
    # --- 1. Resolve target collection keys ---
    target_collections = []  # list of {key, name}

    if payload.collection_ids:
        for cid in payload.collection_ids:
            try:
                col = get_collection(uuid.UUID(cid))
                if col and (col["user_id"] == user["id"] or col["scope"] == "global") and col["is_enabled"]:
                    target_collections.append({"key": col["collection_key"], "name": col["name"]})
            except ValueError:
                pass
    else:
        cols = get_enabled_collections_for_user(user["id"])
        target_collections = [{"key": c["collection_key"], "name": c.get("name", c["collection_key"])} for c in cols]

    if not target_collections:
        return []

    # --- 2. Embed query via Modal ---
    try:
        embedding_service = EmbeddingService()
        query_vecs = await embedding_service.embed(texts=[payload.query])
        if not query_vecs:
            return []
        query_vec = query_vecs[0]
    except Exception as e:
        logger.error(f"Failed to embed search query: {e}")
        raise HTTPException(status_code=503, detail="Embedding service unavailable") from e

    # --- 3. Search each collection table ---
    db = lancedb.connect(LANCEDB_PATH)
    existing_tables = set(db.table_names())
    results = []

    for col_info in target_collections:
        key = col_info["key"]
        if key not in existing_tables:
            continue

        try:
            table = db.open_table(key)
            rows = table.search(query_vec).limit(payload.limit).to_list()
            for row in rows:
                results.append(
                    SearchResult(
                        content=row.get("text", ""),
                        source=row.get("source", "Unknown"),
                        collection_name=col_info["name"],
                        chunk_index=row.get("chunk_index", 0),
                        distance=row.get("_distance", 0.0),
                    )
                )
        except Exception as e:
            logger.warning(f"Search failed for collection '{key}': {e}")

    # Sort by distance (ascending = most relevant)
    results.sort(key=lambda r: r.distance)
    return results[: payload.limit]
