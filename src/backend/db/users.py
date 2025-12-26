"""
User account management operations.
"""
import sqlite3
from typing import Optional, Dict, Any
from .base import DB_PATH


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
