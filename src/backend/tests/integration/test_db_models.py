import pytest
from uuid import uuid4

from src.backend.db.users import create_or_update_user, get_user
from src.backend.db.prompts import save_prompt, get_user_prompts, get_prompt, update_prompt, delete_prompt

def test_user_operations(db_session):
    user_id = "test_user_123"
    
    # Create user
    user = create_or_update_user(
        user_id=user_id,
        email="test@example.com",
        name="Test User",
        picture="http://example.com/pic.jpg"
    )
    assert user["id"] == user_id
    assert user["email"] == "test@example.com"
    
    # Get user
    fetched_user = get_user(user_id)
    assert fetched_user is not None
    assert fetched_user["email"] == "test@example.com"
    
    # Update user
    updated_user = create_or_update_user(
        user_id=user_id,
        email="updated@example.com",
    )
    assert updated_user["email"] == "updated@example.com"

def test_prompt_operations(db_session):
    user_id = "test_user_456"
    # Need to ensure user exists due to foreign key constraints, 
    # but SQLite sometimes doesn't enforce FKs unless PRAGMA foreign_keys=ON
    create_or_update_user(user_id, "prompt_user@example.com")
    
    # Create
    prompt_id = save_prompt(user_id, "Test Prompt", "This is a test.")
    assert prompt_id is not None
    
    # Get multiple
    prompts = get_user_prompts(user_id)
    assert len(prompts) == 1
    assert prompts[0]["title"] == "Test Prompt"
    
    # Get single
    prompt = get_prompt(user_id, prompt_id)
    assert prompt is not None
    assert prompt["content"] == "This is a test."
    
    # Update
    updated = update_prompt(user_id, prompt_id, "Updated Prompt", "Updated content.")
    assert updated is True
    
    prompt = get_prompt(user_id, prompt_id)
    assert prompt["title"] == "Updated Prompt"
    
    # Delete
    deleted = delete_prompt(user_id, prompt_id)
    assert deleted is True
    
    prompts = get_user_prompts(user_id)
    assert len(prompts) == 0

def test_prompt_privacy(db_session):
    """Ensure users cannot access or modify each other's prompts."""
    user_a = "prompt_user_a"
    user_b = "prompt_user_b"
    create_or_update_user(user_a, "a@example.com")
    create_or_update_user(user_b, "b@example.com")
    
    # User A creates a prompt
    prompt_id = save_prompt(user_a, "Secret Prompt", "My secret content")
    
    # User B should not see User A's prompts
    prompts_b = get_user_prompts(user_b)
    assert len(prompts_b) == 0
    
    # User B cannot get User A's specific prompt
    prompt_from_b = get_prompt(user_b, prompt_id)
    assert prompt_from_b is None
    
    # User B cannot update User A's prompt
    updated = update_prompt(user_b, prompt_id, "Hacked", "Hacked")
    assert updated is False
    
    # User B cannot delete User A's prompt
    deleted = delete_prompt(user_b, prompt_id)
    assert deleted is False
    
    # Verify User A's prompt is still intact
    prompt_a = get_prompt(user_a, prompt_id)
    assert prompt_a["title"] == "Secret Prompt"
