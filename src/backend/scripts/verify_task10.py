"""
Verification script for Task 10: Knowledge Base.
Run with: python src/backend/scripts/verify_task10.py
"""
import sys
import os
import uuid
import shutil

# Add src/backend to python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from db.base import init_db, get_session
from db.users import create_or_update_user
from db.models import User
from db import (
    create_collection,
    get_user_collections,
    create_document,
    get_collection_documents,
    delete_collection
)

def verify_task10():
    print("--- Verifying Task 10: Knowledge Base ---")
    
    # 1. Init DB
    print("\n1. Initializing DB...")
    init_db()
    
    # 2. Create Test User
    print("\n2. Creating Test User...")
    user_id = "test_user_verify_10"
    with get_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            create_or_update_user(user_id, "test@example.com", "Test User", "")
            print(f"Created user {user_id}")
        else:
            print(f"User {user_id} exists")

    # 3. Create Collection
    print("\n3. Creating Collection...")
    col_name = "Verification Collection"
    chroma_name = f"verify_{uuid.uuid4().hex[:8]}"
    
    col_id = create_collection(
        name=col_name,
        description="Temp collection for verification",
        chroma_collection_name=chroma_name,
        user_id=user_id,
        scope="private"
    )
    print(f"Created collection ID: {col_id}")
    
    # Verify Model Default
    from db import get_collection
    col_details = get_collection(col_id)
    print(f"Collection Model: {col_details['embedding_model']}")
    assert col_details["embedding_model"] == "models/gemini-embedding-001"
    print("SUCCESS: Embedding model validated.")
    
    # 4. Verify Listing
    print("\n4. Listing Collections...")
    cols = get_user_collections(user_id)
    found = False
    for c in cols:
        print(f"- {c['name']} ({c['scope']}) [{c['id']}]")
        if c['id'] == str(col_id):
            found = True
    
    if found:
        print("SUCCESS: Collection found in list.")
    else:
        print("FAILURE: Collection not found in list.")
        return

    # 5. Add Document
    print("\n5. Adding Document record...")
    # 6. Add Document
    print("\n6. Adding Document record...")
    doc_id = create_document(
        collection_id=col_id,
        filename="test_doc.txt",
        file_type="txt",
        file_size_bytes=100
    )
    print(f"Created document ID: {doc_id}")
    
    # 7. Verify Document Listing
    print("\n7. Listing Documents...")
    docs = get_collection_documents(col_id)
    found_doc = False
    for d in docs:
        print(f"- {d['filename']} ({d['status']}) [{d['id']}]")
        if d['id'] == str(doc_id):
            found_doc = True
            
    if found_doc:
        print("SUCCESS: Document found in list.")
    else:
        print("FAILURE: Document not found in list.")
        
    # 8. Cleanup
    print("\n8. Cleanup...")
    delete_collection(col_id)
    print("Collection deleted.")
    
    print("\n--- Verification Complete ---")

if __name__ == "__main__":
    verify_task10()
