import pytest
from uuid import uuid4

from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token

def test_prompts_unauthorized(client):
    """Ensure unauthorized requests fail with 401."""
    assert client.get("/prompts").status_code == 401
    assert client.get("/prompts/999").status_code == 401
    assert client.post("/prompts", json={"title": "T", "content": "C"}).status_code == 401
    assert client.delete("/prompts/999").status_code == 401
    assert client.put("/prompts/999", json={"title": "T", "content": "C"}).status_code == 401

def test_prompts_crud_lifecycle(client, db_session):
    """Test standard CRUD capabilities for prompts."""
    user_id = "prompt_test_user"
    create_or_update_user(user_id=user_id, email="prompt@example.com")
    token = create_access_token({"sub": user_id, "email": "prompt@example.com"})
    client.cookies.set("access_token", token)
    
    # 1. Create Profile
    res_create = client.post("/prompts", json={"title": "Test Prompt", "content": "You are a specialized orchestrator."})
    assert res_create.status_code == 200
    prompt_data = res_create.json()
    assert prompt_data["title"] == "Test Prompt"
    prompt_id = prompt_data["id"]
    
    # 2. Get Single Profile
    res_get = client.get(f"/prompts/{prompt_id}")
    assert res_get.status_code == 200
    assert res_get.json()["content"] == "You are a specialized orchestrator."
    
    # 3. List Prompts
    res_list = client.get("/prompts")
    assert res_list.status_code == 200
    assert len(res_list.json()["prompts"]) >= 1
    
    # 4. Update Profile
    res_update = client.put(f"/prompts/{prompt_id}", json={"title": "Updated", "content": "Updated content."})
    assert res_update.status_code == 200
    assert res_update.json()["title"] == "Updated"
    
    # 5. Delete Profile
    res_delete = client.delete(f"/prompts/{prompt_id}")
    assert res_delete.status_code == 200
    assert res_delete.json()["id"] == prompt_id
    
    # 6. Verify Deletion
    res_verify = client.get(f"/prompts/{prompt_id}")
    assert res_verify.status_code == 404

def test_prompts_not_found_handling(client, db_session):
    """Ensure missing prompts trigger 404 errors appropriately across PUT/DELETE/GET."""
    user_id = "prompt_404_user"
    create_or_update_user(user_id=user_id, email="prompt404@example.com")
    token = create_access_token({"sub": user_id, "email": "prompt404@example.com"})
    client.cookies.set("access_token", token)
    
    missing_id = 999999
    assert client.get(f"/prompts/{missing_id}").status_code == 404
    assert client.delete(f"/prompts/{missing_id}").status_code == 404
    assert client.put(f"/prompts/{missing_id}", json={"title": "T", "content": "C"}).status_code == 404
