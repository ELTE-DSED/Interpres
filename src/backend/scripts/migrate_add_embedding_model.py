import sys
import os

# Add parent directory to path to import db modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from db.base import get_session

def migrate():
    print("Migrating: Adding embedding_model to vector_collections...")
    try:
        with get_session() as session:
            # Check if column exists first to be safe
            session.execute(text("""
                ALTER TABLE vector_collections 
                ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(100) 
                DEFAULT 'models/text-embedding-004';
            """))
            session.commit()
            print("Migration successful: Added embedding_model column.")
    except Exception as e:
        print(f"Migration failed: {e}")

if __name__ == "__main__":
    migrate()
