"""
Seed global vector collections.
"""
import sys
import os
from pathlib import Path

# Add src/backend to python path to allow imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from db import create_collection, get_enabled_collections_for_user
from db.base import get_session
from db.models import VectorCollection

GLOBAL_COLLECTIONS = [
    {
        "name": "Latin Texts",
        "description": "Classical and medieval Latin text corpus",
        "chroma_collection_name": "latin_texts",
        "scope": "global",
        "embedding_model": "models/gemini-embedding-001"
    },
    {
        "name": "Latin Dictionary",
        "description": "Latin vocabulary and definitions",
        "chroma_collection_name": "latin_dictionary",
        "scope": "global",
        "embedding_model": "models/gemini-embedding-001"
    }
]

def seed_globals():
    """Seed global collections if they don't exist."""
    print("Checking for global collections...")
    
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

if __name__ == "__main__":
    seed_globals()
