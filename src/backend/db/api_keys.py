"""
Encrypted API key storage and management.
"""
import sqlite3
from typing import Optional, Dict
from .base import DB_PATH, get_fernet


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


def get_masked_api_keys(user_id: str) -> Dict[str, str]:
    """Get masked API keys for display (first 4 + last 4 chars)."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT provider, encrypted_key FROM api_keys WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    
    result = {}
    fernet = get_fernet()
    for provider, encrypted_key in rows:
        try:
            decrypted = fernet.decrypt(encrypted_key.encode()).decode()
            if len(decrypted) > 8:
                masked = decrypted[:4] + "•" * (len(decrypted) - 8) + decrypted[-4:]
            else:
                masked = "•" * len(decrypted)
            result[provider] = masked
        except Exception:
            result[provider] = "••••••••"
    
    return result


def delete_api_key(user_id: str, provider: str):
    """Delete an API key."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM api_keys WHERE user_id = ? AND provider = ?", (user_id, provider))
    conn.commit()
    conn.close()
