import pytest
import uuid

from src.backend.db.users import create_or_update_user
from src.backend.db.collections import (
    create_collection, 
    get_user_collections, 
    get_enabled_collections_for_user,
    get_collection,
    update_collection,
    delete_collection,
    create_document,
    get_collection_documents,
    get_document_details,
    update_document_status,
    delete_document_record
)

def test_collection_operations(db_session):
    user_id = "coll_user_1"
    create_or_update_user(user_id, "coll@example.com")
    
    # Create collection
    col_id = create_collection(
        name="Test Collection",
        collection_key="test_coll_key",
        user_id=user_id,
        description="A test collection",
        scope="private"
    )
    assert isinstance(col_id, uuid.UUID)
    
    # Get user collections (should include the new one)
    cols = get_user_collections(user_id, include_global=False)
    assert len(cols) == 1
    assert cols[0]["name"] == "Test Collection"
    
    # Get enabled collections
    cols = get_enabled_collections_for_user(user_id)
    # the function get_enabled_collections checks for scope='global' OR user_id
    assert any(c["collection_key"] == "test_coll_key" for c in cols)
    
    # Update collection
    success = update_collection(col_id, name="Updated Collection", is_enabled=False)
    assert success is True
    
    c = get_collection(col_id)
    assert c["name"] == "Updated Collection"
    assert c["is_enabled"] is False
    
    # Delete collection
    del_key = delete_collection(col_id)
    assert del_key == "test_coll_key"
    assert get_collection(col_id) is None

def test_document_operations(db_session):
    user_id = "doc_user_1"
    create_or_update_user(user_id, "doc@example.com")
    
    col_id = create_collection(
        name="Doc Collection",
        collection_key="doc_coll",
        user_id=user_id
    )
    
    # Create document
    doc_id = create_document(col_id, "test_file.txt", "txt", 100)
    assert isinstance(doc_id, uuid.UUID)
    
    docs = get_collection_documents(col_id)
    assert len(docs) == 1
    assert docs[0]["filename"] == "test_file.txt"
    assert docs[0]["status"] == "pending"
    
    # Get document details
    doc = get_document_details(doc_id)
    assert doc["file_type"] == "txt"
    
    # Update status
    update_document_status(doc_id, status="completed", chunk_count=5, chunk_ids=["1","2","3","4","5"])
    doc = get_document_details(doc_id)
    assert doc["status"] == "completed"
    assert doc["chunk_count"] == 5
    assert len(doc["chunk_ids"]) == 5
    
    # Delete document record
    delete_document_record(doc_id)
    assert get_document_details(doc_id) is None
    docs = get_collection_documents(col_id)
    assert len(docs) == 0

def test_collection_privacy(db_session):
    """Ensure a user cannot see another user's private collections."""
    user_a = "user_a"
    user_b = "user_b"
    create_or_update_user(user_a, "usera@example.com")
    create_or_update_user(user_b, "userb@example.com")
    
    # User A creates a private collection
    col_a_id = create_collection(
        name="User A Private",
        collection_key="user_a_private",
        user_id=user_a,
        scope="private"
    )
    
    # User A creates a global collection
    col_global_id = create_collection(
        name="Global Collection",
        collection_key="global_coll",
        user_id=user_a,
        scope="global"
    )
    
    # User B should NOT see User A's private collection, but SHOULD see the global one
    cols_b = get_user_collections(user_b, include_global=True)
    col_keys_b = [c["collection_key"] for c in cols_b]
    
    assert "user_a_private" not in col_keys_b
    assert "global_coll" in col_keys_b
    
    # User A should see both
    cols_a = get_user_collections(user_a, include_global=True)
    col_keys_a = [c["collection_key"] for c in cols_a]
    
    assert "user_a_private" in col_keys_a
    assert "global_coll" in col_keys_a
