"""
Knowledge base collection and document operations.
"""
import uuid
from typing import Optional, Dict, Any, List
from sqlalchemy import desc, or_
from datetime import datetime

from .base import get_session
from .models import VectorCollection, CollectionDocument

# -----------------------------------------------------------------------------
# Collection Operations
# -----------------------------------------------------------------------------

def create_collection(
    name: str, 
    chroma_collection_name: str, 
    user_id: Optional[str] = None, 
    description: Optional[str] = None, 
    scope: str = "private",
    embedding_model: str = "models/gemini-embedding-001"
) -> uuid.UUID:
    """Create a new vector collection (global or user-private)."""
    with get_session() as session:
        collection = VectorCollection(
            user_id=user_id,
            name=name,
            description=description,
            chroma_collection_name=chroma_collection_name,
            scope=scope,
            embedding_model=embedding_model,
            is_enabled=True
        )
        session.add(collection)
        session.flush()
        return collection.id

def get_user_collections(user_id: str, include_global: bool = True) -> List[Dict[str, Any]]:
    """Get all collections visible to a user (own private + global)."""
    with get_session() as session:
        query = session.query(VectorCollection)
        
        if include_global:
            # User's collections OR global collections
            query = query.filter(
                or_(
                    VectorCollection.user_id == user_id,
                    VectorCollection.scope == "global"
                )
            )
        else:
            query = query.filter(VectorCollection.user_id == user_id)
            
        collections = query.order_by(
            VectorCollection.scope.desc(), # Global first? Or maybe specialized sort
            desc(VectorCollection.created_at)
        ).all()
        
        return [
            {
                "id": str(c.id),
                "user_id": c.user_id,
                "name": c.name,
                "description": c.description,
                "scope": c.scope,
                "embedding_model": c.embedding_model,
                "chroma_collection_name": c.chroma_collection_name,
                "is_enabled": c.is_enabled,
                "document_count": c.document_count,
                "created_at": c.created_at.isoformat() if c.created_at else None
            }
            for c in collections
        ]

def get_enabled_collections_for_user(user_id: str) -> List[Dict[str, Any]]:
    """Get list of active VectorCollection objects for RAG."""
    with get_session() as session:
        collections = session.query(VectorCollection).filter(
            or_(
                VectorCollection.user_id == user_id,
                VectorCollection.scope == "global"
            ),
            VectorCollection.is_enabled == True
        ).all()
        
        return [
            {
                "id": str(c.id),
                "chroma_collection_name": c.chroma_collection_name,
                "embedding_model": c.embedding_model,
                "scope": c.scope,
                "user_id": c.user_id
            }
            for c in collections
        ]

def get_collection(collection_id: uuid.UUID) -> Optional[Dict[str, Any]]:
    """Get details of a specific collection."""
    with get_session() as session:
        c = session.query(VectorCollection).filter(VectorCollection.id == collection_id).first()
        if c:
            return {
                "id": str(c.id),
                "user_id": c.user_id,
                "name": c.name,
                "description": c.description,
                "scope": c.scope,
                "embedding_model": c.embedding_model,
                "chroma_collection_name": c.chroma_collection_name,
                "is_enabled": c.is_enabled,
                "document_count": c.document_count,
                "created_at": c.created_at.isoformat() if c.created_at else None
            }
        return None

def update_collection(collection_id: uuid.UUID, **kwargs) -> bool:
    """Update mutable fields of a collection."""
    allowed_fields = {"name", "description", "is_enabled"}
    
    with get_session() as session:
        c = session.query(VectorCollection).filter(VectorCollection.id == collection_id).first()
        if not c:
            return False
            
        updated = False
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(c, key, value)
                updated = True
        
        return updated

def delete_collection(collection_id: uuid.UUID) -> Optional[str]:
    """Delete a collection and return its chroma_collection_name for cleanup."""
    with get_session() as session:
        c = session.query(VectorCollection).filter(VectorCollection.id == collection_id).first()
        if not c:
            return None
            
        chroma_name = c.chroma_collection_name
        session.delete(c)
        return chroma_name

# -----------------------------------------------------------------------------
# Document Operations
# -----------------------------------------------------------------------------

def create_document(
    collection_id: uuid.UUID,
    filename: str,
    file_type: str,
    file_size_bytes: int = 0
) -> uuid.UUID:
    """Register a new document in a collection."""
    with get_session() as session:
        # Increment document count in collection
        collection = session.query(VectorCollection).filter(VectorCollection.id == collection_id).first()
        if collection:
            collection.document_count += 1
            
        doc = CollectionDocument(
            collection_id=collection_id,
            filename=filename,
            file_type=file_type,
            file_size_bytes=file_size_bytes,
            status="pending"
        )
        session.add(doc)
        session.flush()
        return doc.id

def get_collection_documents(collection_id: uuid.UUID) -> List[Dict[str, Any]]:
    """List documents in a collection."""
    with get_session() as session:
        docs = session.query(CollectionDocument)\
            .filter(CollectionDocument.collection_id == collection_id)\
            .order_by(desc(CollectionDocument.created_at))\
            .all()
            
        return [
            {
                "id": str(d.id),
                "filename": d.filename,
                "file_type": d.file_type,
                "status": d.status,
                "chunk_count": d.chunk_count,
                "error_message": d.error_message,
                "created_at": d.created_at.isoformat() if d.created_at else None
            }
            for d in docs
        ]

def get_document(document_id: uuid.UUID): # Returns ORM object for internal use mainly
    """Get document ORM object (internal use)."""
    with get_session() as session:
        return session.query(CollectionDocument).filter(CollectionDocument.id == document_id).first()

def get_document_details(document_id: uuid.UUID) -> Optional[Dict[str, Any]]:
    """Get document details for API."""
    with get_session() as session:
        d = session.query(CollectionDocument).filter(CollectionDocument.id == document_id).first()
        if d:
            return {
                "id": str(d.id),
                "collection_id": str(d.collection_id),
                "filename": d.filename,
                "file_type": d.file_type,
                "status": d.status,
                "chunk_count": d.chunk_count,
                "chunk_ids": d.chunk_ids,
                "error_message": d.error_message,
                "created_at": d.created_at.isoformat() if d.created_at else None
            }
        return None

def update_document_status(
    document_id: uuid.UUID, 
    status: str, 
    chunk_ids: List[str] = None, 
    chunk_count: int = None,
    error_message: str = None
):
    """Update document status and metadata."""
    with get_session() as session:
        d = session.query(CollectionDocument).filter(CollectionDocument.id == document_id).first()
        if d:
            d.status = status
            if chunk_ids is not None:
                d.chunk_ids = chunk_ids
            if chunk_count is not None:
                d.chunk_count = chunk_count
            if error_message is not None:
                d.error_message = error_message

def delete_document_record(document_id: uuid.UUID):
    """Delete a document record (and decrement collection count)."""
    with get_session() as session:
        d = session.query(CollectionDocument).filter(CollectionDocument.id == document_id).first()
        if d:
            # Decrement count
            collection = session.query(VectorCollection).filter(VectorCollection.id == d.collection_id).first()
            if collection and collection.document_count > 0:
                collection.document_count -= 1
                
            session.delete(d)

def seed_global_collections():
    """Seed global collections if they don't exist."""
    print("Checking for global collections...")
    
    GLOBAL_COLLECTIONS = [
        {
            "name": "Latin Texts",
            "description": "Classical and medieval Latin text corpus",
            "chroma_collection_name": "latin_texts",
            "scope": "global"
        },
        {
            "name": "Latin Dictionary",
            "description": "Latin vocabulary and definitions",
            "chroma_collection_name": "latin_dictionary",
            "scope": "global"
        }
    ]
    
    with get_session() as session:
        for col_data in GLOBAL_COLLECTIONS:
            exists = session.query(VectorCollection).filter(
                VectorCollection.chroma_collection_name == col_data["chroma_collection_name"]
            ).first()
            
            if not exists:
                print(f"Creating global collection: {col_data['name']}")
                create_collection(
                    name=col_data["name"],
                    description=col_data["description"],
                    chroma_collection_name=col_data["chroma_collection_name"],
                    scope=col_data["scope"],
                    user_id=None
                )
            else:
                print(f"Global collection already exists: {col_data['name']}")
