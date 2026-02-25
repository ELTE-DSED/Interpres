import pytest
from src.backend.db.users import create_or_update_user
from src.backend.db.api_keys import (
    save_api_key,
    get_active_api_keys_batch,
    delete_api_key_by_id,
    delete_api_key,
    get_active_api_key,
    get_api_key,
    get_user_api_keys,
    get_all_api_keys,
    get_masked_api_keys,
    set_active_api_key
)

def test_api_key_crud_lifecycle(db_session):
    """Test creating, decrypting, and revoking API keys."""
    user_id = "key_user_1"
    create_or_update_user(user_id=user_id, email="keyuser@example.com")
    
    # 1. Create multiple API keys (Mock encryption is handled in conftest by default via environment variables)
    openai_key_id = save_api_key(user_id, "openai", "sk-test-openai-key")
    modal_key_id = save_api_key(user_id, "modal", "sk-test-modal-key")
    
    assert openai_key_id is not None
    assert modal_key_id is not None
    
    # 2. Fetch and decrypt active api keys efficiently using batch
    keys = get_active_api_keys_batch(user_id)
    
    assert "openai" in keys
    assert "modal" in keys
    
    # Verify the values were correctly (mock) decrypted
    assert keys["openai"] == "sk-test-openai-key"
    assert keys["modal"] == "sk-test-modal-key"
    
    # 3. Revoke one key (by deleting it)
    revoked = delete_api_key_by_id(user_id, openai_key_id)
    assert revoked is True
    
    # 4. Verify list structure after revocation
    updated_keys = get_active_api_keys_batch(user_id)
    assert "openai" not in updated_keys
    assert "modal" in updated_keys
    assert updated_keys["modal"] == "sk-test-modal-key"

def test_api_key_isolation(db_session):
    """Test that users cannot fetch or revoke each other's keys."""
    user_a = "key_user_a"
    user_b = "key_user_b"
    create_or_update_user(user_id=user_a, email="keya@example.com")
    create_or_update_user(user_id=user_b, email="keyb@example.com")
    
    key_a_id = save_api_key(user_a, "openai", "sk-user-a-secret")
    
    # User B should have no keys
    keys_b = get_active_api_keys_batch(user_b)
    assert len(keys_b) == 0
    
    # User B tries to revoke User A's key
    assert delete_api_key_by_id(user_b, key_a_id) is False
    
    # Verify User A still has their key
    keys_a = get_active_api_keys_batch(user_a)
    assert "openai" in keys_a
    assert keys_a["openai"] == "sk-user-a-secret"

def test_api_key_extended_reads_and_masking(db_session):
    """Test getting individual active keys, masked variations, and list properties."""
    user_id = "key_user_mask"
    create_or_update_user(user_id=user_id, email="mask@example.com")
    
    # Save a long key and a short key to test both masking branches
    save_api_key(user_id, "long_provider", "sk-this-is-a-very-long-test-key-for-masking", name="Long Key")
    save_api_key(user_id, "short_id", "shorty", name="Short Key")
    
    # test get_active_api_key and get_api_key alias
    assert get_active_api_key(user_id, "long_provider") == "sk-this-is-a-very-long-test-key-for-masking"
    assert get_api_key(user_id, "long_provider") == "sk-this-is-a-very-long-test-key-for-masking"
    assert get_active_api_key(user_id, "nonexistent") is None
    
    # test get_user_api_keys (boolean mapping)
    flags = get_user_api_keys(user_id)
    assert flags.get("long_provider") is True
    assert flags.get("short_id") is True
    assert flags.get("nonexistent") is None
    
    # test get_masked_api_keys
    masked = get_masked_api_keys(user_id)
    assert masked["long_provider"] == "sk-t" + "•" * 35 + "king"
    assert masked["short_id"] == "••••••"
    
    # test get_all_api_keys (metadata inclusion)
    all_keys = get_all_api_keys(user_id)
    assert len(all_keys) == 2
    long_k = next(k for k in all_keys if k["provider"] == "long_provider")
    assert long_k["name"] == "Long Key"
    assert long_k["is_active"] is True
    assert long_k["masked_key"] == "sk-t" + "•" * 35 + "king"
    assert long_k["created_at"] is not None

def test_set_active_key_toggles(db_session):
    """Test setting an older key to active deactivates the current active key."""
    user_id = "key_user_toggle"
    create_or_update_user(user_id=user_id, email="toggle@example.com")
    
    k1 = save_api_key(user_id, "provider1", "key1", name="K1", set_active=True)
    k2 = save_api_key(user_id, "provider1", "key2", name="K2", set_active=True)
    
    # Verify k2 is the active one
    assert get_active_api_key(user_id, "provider1") == "key2"
    
    # Toggle back to k1
    success = set_active_api_key(user_id, k1)
    assert success is True
    
    # Toggle failure
    assert set_active_api_key(user_id, 999999) is False
    
    # Verify k1 is active again
    assert get_active_api_key(user_id, "provider1") == "key1"
    all_k = get_all_api_keys(user_id)
    for k in all_k:
        if k["id"] == k1:
            assert k["is_active"] is True
        elif k["id"] == k2:
            assert k["is_active"] is False

def test_legacy_delete_api_key(db_session):
    """Test bulk provider deletion."""
    user_id = "key_user_del"
    create_or_update_user(user_id=user_id, email="del@example.com")
    
    save_api_key(user_id, "p1", "k1")
    save_api_key(user_id, "p1", "k2", set_active=False)
    
    assert len(get_all_api_keys(user_id)) == 2
    delete_api_key(user_id, "p1")
    assert len(get_all_api_keys(user_id)) == 0

from unittest.mock import patch
def test_api_key_decryption_exception(db_session):
    """Test that decryption exceptions gracefully return None or ••••••••."""
    user_id = "key_user_err"
    create_or_update_user(user_id=user_id, email="err@example.com")
    save_api_key(user_id, "p1", "k1")
    
    # Force decrypt to raise an Exception
    with patch("src.backend.db.api_keys.get_fernet") as mock_fernet:
        mock_fernet.return_value.decrypt.side_effect = Exception("Mock Corrupted Key")
        
        # get_active_api_key falls back to None
        assert get_active_api_key(user_id, "p1") is None
        
        # get_all_api_keys falls back to "••••••••"
        all_k = get_all_api_keys(user_id)
        assert all_k[0]["masked_key"] == "••••••••"
        
        # get_masked_api_keys falls back to "••••••••"
        masked = get_masked_api_keys(user_id)
        assert masked["p1"] == "••••••••"
        
        # get_active_api_keys_batch bypasses returning it completely
        batch = get_active_api_keys_batch(user_id)
        assert "p1" not in batch
