import os
import sys

# Add src/backend to the path to import from db.base
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from dotenv import load_dotenv

env_path = os.path.join(os.path.dirname(__file__), '..', '..', '..', '.env')
load_dotenv(env_path)

from sqlalchemy import text
from db.base import engine

def run_migration():
    with engine.connect() as conn:
        try:
            print("Adding is_shared column...")
            conn.execute(text("ALTER TABLE translations ADD COLUMN IF NOT EXISTS is_shared BOOLEAN NOT NULL DEFAULT FALSE;"))
            
            print("Adding share_id column...")
            conn.execute(text("ALTER TABLE translations ADD COLUMN IF NOT EXISTS share_id UUID UNIQUE;"))
            
            conn.commit()
            print("Migration successful")
        except Exception as e:
            print(f"Migration failed: {e}")

if __name__ == "__main__":
    run_migration()
