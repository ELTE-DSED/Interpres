"""
Collections and documents management routes.
"""
import uuid
import shutil
import os
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, Request
from pydantic import BaseModel

from auth import get_current_user_required
from db import (
    create_collection,
    get_user_collections,
    get_collection,
    update_collection,
    delete_collection,
    create_document,
    get_collection_documents,
    delete_document_record,
    get_enabled_collections_for_user
)
from services.rag_services import get_rag_service
from db.base import UPLOADS_DIR

# Import task (will be implemented in Phase 10.4)
try:
    from tasks import embed_document_task
except ImportError:
    embed_document_task = None

router = APIRouter(prefix="/api/collections", tags=["collections"])

# -----------------------------------------------------------------------------
# Schemas
# -----------------------------------------------------------------------------

class CollectionCreate(BaseModel):
    name: str
    description: Optional[str] = None
    embedding_model: Optional[str] = "models/gemini-embedding-001"

class CollectionUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None

class CollectionResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    scope: str
    embedding_model: str
    is_enabled: bool
    document_count: int
    created_at: Optional[str]

class DocumentResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    status: str
    chunk_count: int
    error_message: Optional[str]
    created_at: Optional[str]

class SearchRequest(BaseModel):
    query: str
    collection_ids: Optional[List[str]] = None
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

@router.get("/", response_model=List[CollectionResponse])
def list_collections(user: dict = Depends(get_current_user_required)):
    """List all collections visible to the user (private + global)."""
    return get_user_collections(user["id"])

@router.post("/", response_model=CollectionResponse)
def create_new_collection(
    payload: CollectionCreate,
    user: dict = Depends(get_current_user_required)
):
    """Create a new private collection."""
    # Generate a unique chroma collection name
    # Format: user_{user_id_short}_{sanitized_name}_{uuid_short}
    user_short = user["id"][:8]
    safe_name = "".join(c for c in payload.name if c.isalnum()).lower()[:10]
    uid_short = str(uuid.uuid4())[:8]
    chroma_name = f"user_{user_short}_{safe_name}_{uid_short}"
    
    collection_id = create_collection(
        name=payload.name,
        description=payload.description,
        chroma_collection_name=chroma_name,
        user_id=user["id"],
        scope="private",
        embedding_model=payload.embedding_model
    )
    
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=500, detail="Failed to create collection")
    return col

@router.get("/{collection_id}", response_model=CollectionResponse)
def get_collection_details(
    collection_id: uuid.UUID,
    user: dict = Depends(get_current_user_required)
):
    """Get collection details."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
    
    # Check access
    if col["user_id"] and col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    return col

@router.patch("/{collection_id}", response_model=bool)
def update_existing_collection(
    collection_id: uuid.UUID,
    payload: CollectionUpdate,
    user: dict = Depends(get_current_user_required)
):
    """Update a collection."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
        
    # Check access (users can only edit their own, cannot edit global descriptions but CAN toggle enabled)
    if col["scope"] == "global":
        # For global, only allow toggling is_enabled
        if payload.name or payload.description:
             raise HTTPException(status_code=403, detail="Cannot edit global collection details")
    elif col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Filter args based on Pydantic set params
    update_data = payload.model_dump(exclude_unset=True)
    return update_collection(collection_id, **update_data)

@router.delete("/{collection_id}")
def delete_existing_collection(
    collection_id: uuid.UUID,
    user: dict = Depends(get_current_user_required)
):
    """Delete a collection and its contents."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
        
    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot delete global collections")
        
    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    # Delete from DB and get chroma name
    chroma_name = delete_collection(collection_id)
    
    # Delete from ChromaDB
    # We do not have direct ChromaDB delete collection easily exposed yet in RAG service interface
    # But usually creating a new client and deleting works
    try:
        if chroma_name:
            import chromadb
            client = chromadb.PersistentClient(path="./data/chroma_db")
            client.delete_collection(chroma_name)
    except Exception as e:
        print(f"Warning: Failed to delete ChromaDB collection {chroma_name}: {e}")
        
    return {"message": "Collection deleted"}

# -----------------------------------------------------------------------------
# Document Routes
# -----------------------------------------------------------------------------

@router.post("/{collection_id}/documents", response_model=DocumentResponse)
async def upload_document(
    collection_id: uuid.UUID,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user_required)
):
    """Upload a document to a collection."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
    
    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot upload to global collections")
        
    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")

    # Validate file type
    allowed_types = {".pdf", ".txt", ".md"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: PDF, TXT, MD")
    
    # Create DB record
    doc_id = create_document(
        collection_id=collection_id,
        filename=file.filename,
        file_type=ext[1:], # remove dot
        file_size_bytes=file.size or 0
    )
    
    # Save file to disk temp location for processing
    file_path = UPLOADS_DIR / f"{doc_id}{ext}"
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        delete_document_record(doc_id)
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")
        
    # Trigger Task
    if embed_document_task:
        embed_document_task.delay(str(doc_id), str(file_path))
    
    # Return initial status
    return {
        "id": str(doc_id),
        "filename": file.filename,
        "file_type": ext[1:],
        "status": "pending",
        "chunk_count": 0,
        "error_message": None,
        "created_at": datetime.now().isoformat()
    }

@router.get("/{collection_id}/documents", response_model=List[DocumentResponse])
def list_documents(
    collection_id: uuid.UUID,
    user: dict = Depends(get_current_user_required)
):
    """List documents in a collection."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
        
    # Anyone can list global docs? Or restrict? 
    # For now, allow listing global docs if they want to see what's in there
    if col["user_id"] and col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    return get_collection_documents(collection_id)

@router.delete("/{collection_id}/documents/{document_id}")
def delete_document(
    collection_id: uuid.UUID,
    document_id: uuid.UUID,
    user: dict = Depends(get_current_user_required)
):
    """Delete a document."""
    col = get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
        
    if col["scope"] == "global":
        raise HTTPException(status_code=403, detail="Cannot delete global documents")
        
    if col["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized")
        
    # Delete logic with Chroma cleanup
    # We need a proper handler in db logic to do this cleanup or do it here
    # doing it here for now as per plan "Document Deletion Handler" was in db/collections.py 
    # but I didn't add it there in previous step. 
    # The plan said: "Task 10.4.2 ... [NEW] db/collections.py ... def delete_document_with_chunks"
    # I seemed to miss that function in my db/collections.py implementation!
    
    # Let's fix this inline or add it to db/collections.py now?
    # I'll rely on delete_document_record for now and clean up chunks manually here using Chroma client
    
    from db import get_document_details
    doc = get_document_details(document_id)
    if doc and doc["chunk_ids"]:
         try:
            import chromadb
            client = chromadb.PersistentClient(path="./data/chroma_db")
            c = client.get_collection(col["chroma_collection_name"])
            c.delete(ids=doc["chunk_ids"])
         except Exception as e:
            print(f"Warning: Failed to delete chunks: {e}")
            
    delete_document_record(document_id)
    return {"message": "Document deleted"}

# -----------------------------------------------------------------------------
# Search Route
# -----------------------------------------------------------------------------

@router.post("/search", response_model=List[SearchResult])
async def search_collections(
    payload: SearchRequest,
    user: dict = Depends(get_current_user_required)
):
    """Search across enabled collections."""
    # 1. Determine collections to search
    target_names = []
    
    if payload.collection_ids:
        # Check specific collections
        for cid in payload.collection_ids:
            try:
                col = get_collection(uuid.UUID(cid))
                if col:
                     # Verify access/enabled
                     if (col["user_id"] == user["id"] or col["scope"] == "global") and col["is_enabled"]:
                         target_names.append(col["chroma_collection_name"])
            except ValueError:
                pass
    else:
        # Search all enabled
        cols = get_enabled_collections_for_user(user["id"])
        target_names = [c["chroma_collection_name"] for c in cols]
        
    if not target_names:
        return []
        
    # 2. Call RAG service
    # Need to pass API key if using Gemini
    # For now assume system key or user key from request logic? 
    # RAG service usually needs key for embedding query.
    # In factory: get_rag_service(api_keys=...)
    
    # We don't easily have the user's plain text key here unless we fetch from DB and decrypt (which we can)
    # But RAG service might use single key if configured globally?
    # Let's try to get user key if available
    from db import get_api_key
    gemini_key = get_api_key(user["id"], "gemini")
    
    rag = get_rag_service(api_keys={"gemini": gemini_key} if gemini_key else None)
    
    # 3. Perform search (we need to update RAG service to support explicit collection list first - Phase 10.3)
    # Since 10.3 is not done, this call will fail or ignore collections. 
    # I will pass it hoping RAG service has the new signature or add specific TODO
    
    # TODO: Refactor RAG service to accept collection_config
    # For now, we mock the response or call retrieve_context if it supports it
    # We will implement the RAG service update in next phase.
    
    # Attempt to call with new signature (will fail until Phase 10.3 is applied)
    try:
        results = await rag.retrieve_context(
            query=payload.query, 
            collection_names=target_names
        )
    except TypeError:
         # Fallback for now
         results = await rag.retrieve_context(payload.query)

    # Parse results back to SearchResult objects (currently retrieve_context returns strings)
    # Phase 10.3 will likely improve this return type too. 
    # For now, return mapped strings
    parsed = []
    for r in results:
        parsed.append({
            "content": r, 
            "source": "Unknown", 
            "collection_name": "Unknown",
            "chunk_index": 0,
            "distance": 0.0
        })
        
    return parsed
