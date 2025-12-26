"""
Shared database infrastructure and initialization.

This module contains the core database configuration, encryption utilities,
and schema initialization for all tables.
"""
import os
import sqlite3
from pathlib import Path
from cryptography.fernet import Fernet

# Database path
DB_PATH = Path(__file__).parent.parent / "interpres.db"

# Uploads directory for images
UPLOADS_DIR = Path(__file__).parent.parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

# Encryption key - in production, use environment variable
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", Fernet.generate_key().decode())


def get_fernet():
    """Get Fernet instance for encryption/decryption."""
    return Fernet(ENCRYPTION_KEY.encode() if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY)


def init_db():
    """Initialize the database schema for all tables."""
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
            final_prompt TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    # Migration: add image_path column if it doesn't exist
    try:
        cursor.execute("ALTER TABLE translations ADD COLUMN image_path TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Migration: add final_prompt column if it doesn't exist
    try:
        cursor.execute("ALTER TABLE translations ADD COLUMN final_prompt TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Prompts table (user's saved prompts gallery)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prompts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    
    conn.commit()
    conn.close()


# Initialize DB on module import
init_db()
