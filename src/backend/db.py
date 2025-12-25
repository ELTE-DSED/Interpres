"""
Database module for user storage, encrypted API keys, and translation history.
"""
import os
import sqlite3
import uuid
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List
from cryptography.fernet import Fernet
from datetime import datetime

# Database path
DB_PATH = Path(__file__).parent / "interpres.db"

# Uploads directory for images
UPLOADS_DIR = Path(__file__).parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

# Encryption key - in production, use environment variable
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", Fernet.generate_key().decode())

def get_fernet():
    """Get Fernet instance for encryption/decryption."""
    return Fernet(ENCRYPTION_KEY.encode() if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY)

def init_db():
    """Initialize the database schema."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            name TEXT,
            picture TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # API Keys table (encrypted)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS api_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            provider TEXT NOT NULL,
            encrypted_key TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            UNIQUE(user_id, provider)
        )
    """)
    
    # Translations table (history)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS translations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            image_name TEXT,
            image_path TEXT,
            ocr_model TEXT,
            correction_model TEXT,
            llm_model TEXT,
            ocr_text TEXT,
            corrected_text TEXT,
            rag_context TEXT,
            llm_response TEXT,
            prompt TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Migration: add image_path column if it doesn't exist
    try:
        cursor.execute("ALTER TABLE translations ADD COLUMN image_path TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    conn.commit()
    conn.close()

def get_user(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user by ID."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_or_update_user(user_id: str, email: str, name: str = None, picture: str = None) -> Dict[str, Any]:
    """Create or update a user."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (id, email, name, picture) VALUES (?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET email=?, name=?, picture=?
    """, (user_id, email, name, picture, email, name, picture))
    conn.commit()
    conn.close()
    return {"id": user_id, "email": email, "name": name, "picture": picture}

def save_api_key(user_id: str, provider: str, api_key: str):
    """Save an encrypted API key for a user."""
    fernet = get_fernet()
    encrypted = fernet.encrypt(api_key.encode()).decode()
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO api_keys (user_id, provider, encrypted_key) VALUES (?, ?, ?)
        ON CONFLICT(user_id, provider) DO UPDATE SET encrypted_key=?
    """, (user_id, provider, encrypted, encrypted))
    conn.commit()
    conn.close()

def get_api_key(user_id: str, provider: str) -> Optional[str]:
    """Get decrypted API key for a user and provider."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT encrypted_key FROM api_keys WHERE user_id = ? AND provider = ?",
        (user_id, provider)
    )
    row = cursor.fetchone()
    conn.close()
    
    if row:
        fernet = get_fernet()
        return fernet.decrypt(row[0].encode()).decode()
    return None

def get_user_api_keys(user_id: str) -> Dict[str, bool]:
    """Get which providers have API keys saved (without revealing keys)."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT provider FROM api_keys WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return {row[0]: True for row in rows}

def delete_api_key(user_id: str, provider: str):
    """Delete an API key."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM api_keys WHERE user_id = ? AND provider = ?", (user_id, provider))
    conn.commit()
    conn.close()


# Translation History Functions

def save_image_file(image_data: bytes, original_name: str, user_id: str) -> str:
    """Save image to uploads directory and return the relative path."""
    # Generate unique filename
    ext = Path(original_name).suffix.lower() or ".png"
    filename = f"{user_id}_{uuid.uuid4().hex}{ext}"
    filepath = UPLOADS_DIR / filename
    
    with open(filepath, "wb") as f:
        f.write(image_data)
    
    return filename  # Return just filename, not full path

def save_translation(
    user_id: str,
    image_name: str,
    image_data: Optional[bytes],
    ocr_model: str,
    correction_model: str,
    llm_model: str,
    ocr_text: str,
    corrected_text: str,
    rag_context: List[str],
    llm_response: str,
    prompt: str
) -> int:
    """Save a translation to history and return the ID."""
    import json
    
    # Save image file if provided
    image_path = None
    if image_data:
        image_path = save_image_file(image_data, image_name, user_id)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO translations 
        (user_id, image_name, image_path, ocr_model, correction_model, llm_model, 
         ocr_text, corrected_text, rag_context, llm_response, prompt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id, image_name, image_path, ocr_model, correction_model, llm_model,
        ocr_text, corrected_text, json.dumps(rag_context), llm_response, prompt
    ))
    translation_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return translation_id


def get_user_translations(user_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
    """Get user's translation history, ordered by most recent first."""
    import json
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM translations 
        WHERE user_id = ? 
        ORDER BY created_at DESC 
        LIMIT ? OFFSET ?
    """, (user_id, limit, offset))
    rows = cursor.fetchall()
    conn.close()
    
    translations = []
    for row in rows:
        t = dict(row)
        # Parse rag_context from JSON
        try:
            t["rag_context"] = json.loads(t["rag_context"]) if t["rag_context"] else []
        except:
            t["rag_context"] = []
        translations.append(t)
    
    return translations


def get_translation(translation_id: int, user_id: str) -> Optional[Dict[str, Any]]:
    """Get a specific translation by ID (with user verification)."""
    import json
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM translations WHERE id = ? AND user_id = ?",
        (translation_id, user_id)
    )
    row = cursor.fetchone()
    conn.close()
    
    if row:
        t = dict(row)
        try:
            t["rag_context"] = json.loads(t["rag_context"]) if t["rag_context"] else []
        except:
            t["rag_context"] = []
        return t
    return None


def delete_translation(translation_id: int, user_id: str) -> bool:
    """Delete a translation and its image file (with user verification). Returns True if deleted."""
    import os
    
    # First get the translation to find the image path
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT image_path FROM translations WHERE id = ? AND user_id = ?",
        (translation_id, user_id)
    )
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        return False
    
    image_path = row["image_path"] if row else None
    
    # Delete the translation record
    cursor.execute(
        "DELETE FROM translations WHERE id = ? AND user_id = ?",
        (translation_id, user_id)
    )
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    
    # Delete the image file if it exists
    if deleted and image_path:
        image_file = UPLOADS_DIR / image_path
        if image_file.exists():
            try:
                os.remove(image_file)
            except Exception as e:
                print(f"[DB] Warning: Could not delete image file {image_path}: {e}")
    
    return deleted


def get_user_translation_count(user_id: str) -> int:
    """Get total count of user's translations."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM translations WHERE user_id = ?", (user_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count


# Initialize DB on module import
init_db()

