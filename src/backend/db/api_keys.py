"""
Encrypted API key storage and management.
"""
from typing import Optional, Dict
from .base import get_session, get_fernet
from .models import ApiKey

def save_api_key(user_id: str, provider: str, api_key: str):
    """Save an encrypted API key for a user."""
    fernet = get_fernet()
    encrypted = fernet.encrypt(api_key.encode()).decode()
    
    with get_session() as session:
        # Check existing
        existing = session.query(ApiKey).filter(
            ApiKey.user_id == user_id, 
            ApiKey.provider == provider
        ).first()
        
        if existing:
            existing.encrypted_key = encrypted
        else:
            new_key = ApiKey(user_id=user_id, provider=provider, encrypted_key=encrypted)
            session.add(new_key)

def get_api_key(user_id: str, provider: str) -> Optional[str]:
    """Get decrypted API key for a user and provider."""
    with get_session() as session:
        key_record = session.query(ApiKey).filter(
            ApiKey.user_id == user_id,
            ApiKey.provider == provider
        ).first()
        
        if key_record:
            fernet = get_fernet()
            try:
                return fernet.decrypt(key_record.encrypted_key.encode()).decode()
            except Exception:
                return None
        return None

def get_user_api_keys(user_id: str) -> Dict[str, bool]:
    """Get which providers have API keys saved (without revealing keys)."""
    with get_session() as session:
        keys = session.query(ApiKey.provider).filter(ApiKey.user_id == user_id).all()
        # keys is list of tuples like [('openai',), ('gemini',)]
        return {k[0]: True for k in keys}

def get_masked_api_keys(user_id: str) -> Dict[str, str]:
    """Get masked API keys for display (first 4 + last 4 chars)."""
    with get_session() as session:
        keys = session.query(ApiKey).filter(ApiKey.user_id == user_id).all()
        
        result = {}
        fernet = get_fernet()
        
        for k in keys:
            try:
                decrypted = fernet.decrypt(k.encrypted_key.encode()).decode()
                if len(decrypted) > 8:
                    masked = decrypted[:4] + "•" * (len(decrypted) - 8) + decrypted[-4:]
                else:
                    masked = "•" * len(decrypted)
                result[k.provider] = masked
            except Exception:
                result[k.provider] = "••••••••"
        
        return result

def delete_api_key(user_id: str, provider: str):
    """Delete an API key."""
    with get_session() as session:
        session.query(ApiKey).filter(
            ApiKey.user_id == user_id,
            ApiKey.provider == provider
        ).delete()
