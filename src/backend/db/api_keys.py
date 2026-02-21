"""
Encrypted API key storage and management.
Supports multiple keys per provider with one active key.
"""

from .base import get_fernet, get_session
from .models import ApiKey


def save_api_key(user_id: str, provider: str, api_key: str, name: str = "Default", set_active: bool = True) -> int:
    """
    Save an encrypted API key for a user.
    If set_active is True, deactivates other keys for this provider.
    Returns the key ID.
    """
    fernet = get_fernet()
    encrypted = fernet.encrypt(api_key.encode()).decode()

    with get_session() as session:
        # If setting as active, deactivate other keys for this provider
        if set_active:
            session.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.provider == provider).update(
                {"is_active": False}
            )

        # Create new key
        new_key = ApiKey(user_id=user_id, provider=provider, name=name, encrypted_key=encrypted, is_active=set_active)
        session.add(new_key)
        session.flush()
        return new_key.id


def get_active_api_key(user_id: str, provider: str) -> str | None:
    """Get decrypted active API key for a user and provider."""
    with get_session() as session:
        key_record = (
            session.query(ApiKey)
            .filter(ApiKey.user_id == user_id, ApiKey.provider == provider, ApiKey.is_active.is_(True))
            .first()
        )

        if key_record:
            fernet = get_fernet()
            try:
                return fernet.decrypt(key_record.encrypted_key.encode()).decode()
            except Exception:
                return None
        return None


def get_api_key(user_id: str, provider: str) -> str | None:
    """Alias for get_active_api_key for backward compatibility."""
    return get_active_api_key(user_id, provider)


def get_user_api_keys(user_id: str) -> dict[str, bool]:
    """Get which providers have active API keys saved (without revealing keys)."""
    with get_session() as session:
        keys = session.query(ApiKey.provider).filter(ApiKey.user_id == user_id, ApiKey.is_active.is_(True)).all()
        return {k[0]: True for k in keys}


def get_all_api_keys(user_id: str) -> list[dict]:
    """Get all API keys for a user (masked, with metadata)."""
    with get_session() as session:
        keys = (
            session.query(ApiKey)
            .filter(ApiKey.user_id == user_id)
            .order_by(ApiKey.provider, ApiKey.created_at.desc())
            .all()
        )

        result = []
        fernet = get_fernet()

        for k in keys:
            try:
                decrypted = fernet.decrypt(k.encrypted_key.encode()).decode()
                if len(decrypted) > 8:
                    masked = decrypted[:4] + "•" * (len(decrypted) - 8) + decrypted[-4:]
                else:
                    masked = "•" * len(decrypted)
            except Exception:
                masked = "••••••••"

            result.append(
                {
                    "id": k.id,
                    "provider": k.provider,
                    "name": k.name,
                    "masked_key": masked,
                    "is_active": k.is_active,
                    "created_at": k.created_at.isoformat() if k.created_at else None,
                }
            )

        return result


def get_masked_api_keys(user_id: str) -> dict[str, str]:
    """Get masked active API keys for display (first 4 + last 4 chars)."""
    with get_session() as session:
        keys = session.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.is_active.is_(True)).all()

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


def set_active_api_key(user_id: str, key_id: int) -> bool:
    """Set a specific key as active for its provider, deactivating others."""
    with get_session() as session:
        # Get the key to find its provider
        key = session.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == user_id).first()

        if not key:
            return False

        # Deactivate all keys for this provider
        session.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.provider == key.provider).update(
            {"is_active": False}
        )

        # Activate the selected key
        key.is_active = True
        return True


def delete_api_key(user_id: str, provider: str):
    """Delete all API keys for a provider (legacy compat)."""
    with get_session() as session:
        session.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.provider == provider).delete()


def delete_api_key_by_id(user_id: str, key_id: int) -> bool:
    """Delete a specific API key by ID."""
    with get_session() as session:
        deleted = session.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == user_id).delete()
        return deleted > 0


def get_active_api_keys_batch(user_id: str) -> dict[str, str]:
    """Get all active decrypted API keys for a user in a single query."""
    with get_session() as session:
        keys = session.query(ApiKey).filter(ApiKey.user_id == user_id, ApiKey.is_active.is_(True)).all()

        fernet = get_fernet()
        result = {}
        for k in keys:
            try:
                result[k.provider] = fernet.decrypt(k.encrypted_key.encode()).decode()
            except Exception:
                pass
        return result
