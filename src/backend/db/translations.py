"""
Translation history and image storage operations.
"""
import os
import json
import uuid
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any, List
from .base import DB_PATH, UPLOADS_DIR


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
    prompt: str,
    final_prompt: Optional[str] = None
) -> int:
    """Save a translation to history and return the ID."""
    # Save image file if provided
    image_path = None
    if image_data:
        image_path = save_image_file(image_data, image_name, user_id)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO translations 
        (user_id, image_name, image_path, ocr_model, correction_model, llm_model, 
         ocr_text, corrected_text, rag_context, llm_response, prompt, final_prompt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id, image_name, image_path, ocr_model, correction_model, llm_model,
        ocr_text, corrected_text, json.dumps(rag_context), llm_response, prompt, final_prompt
    ))
    translation_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return translation_id


def get_user_translations(user_id: str, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
    """Get user's translation history, ordered by most recent first."""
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


def delete_all_translations(user_id: str) -> int:
    """Delete all translations and their image files for a user. Returns count of deleted translations."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # First get all image paths for this user
    cursor.execute(
        "SELECT image_path FROM translations WHERE user_id = ?",
        (user_id,)
    )
    rows = cursor.fetchall()
    image_paths = [row["image_path"] for row in rows if row["image_path"]]
    
    # Delete all translation records
    cursor.execute(
        "DELETE FROM translations WHERE user_id = ?",
        (user_id,)
    )
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()
    
    # Delete all image files
    for image_path in image_paths:
        image_file = UPLOADS_DIR / image_path
        if image_file.exists():
            try:
                os.remove(image_file)
            except Exception as e:
                print(f"[DB] Warning: Could not delete image file {image_path}: {e}")
    
    return deleted_count


def get_user_translation_count(user_id: str) -> int:
    """Get total count of user's translations."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM translations WHERE user_id = ?", (user_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count
