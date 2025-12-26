"""
User prompt gallery operations.
"""
import sqlite3
from typing import Optional, Dict, Any, List
from .base import DB_PATH


def save_prompt(user_id: str, title: str, content: str) -> int:
    """Save a new prompt to user's gallery."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO prompts (user_id, title, content) VALUES (?, ?, ?)",
        (user_id, title, content)
    )
    prompt_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return prompt_id


def get_user_prompts(user_id: str) -> List[Dict[str, Any]]:
    """Get all prompts for a user."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM prompts WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_prompt(user_id: str, prompt_id: int) -> Optional[Dict[str, Any]]:
    """Get a single prompt by ID."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM prompts WHERE id = ? AND user_id = ?",
        (prompt_id, user_id)
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def update_prompt(user_id: str, prompt_id: int, title: str, content: str) -> bool:
    """Update a prompt by ID. Returns True if updated."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE prompts SET title = ?, content = ? WHERE id = ? AND user_id = ?",
        (title, content, prompt_id, user_id)
    )
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def delete_prompt(user_id: str, prompt_id: int) -> bool:
    """Delete a prompt by ID. Returns True if deleted."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM prompts WHERE id = ? AND user_id = ?",
        (prompt_id, user_id)
    )
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted
