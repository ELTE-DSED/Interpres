from unittest.mock import patch

from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


def test_user_unauthorized(client):
    assert client.get("/user/api-keys").status_code == 401
    assert client.get("/user/api-keys/all").status_code == 401
    assert client.get("/user/api-keys/masked").status_code == 401
    assert client.post("/user/api-keys/custom_provider", json={"api_key": "val"}).status_code == 401
    assert client.delete("/user/api-keys/custom_provider").status_code == 401
    assert client.delete("/user/api-keys/id/1").status_code == 401
    assert client.post("/user/api-keys/activate", json={"key_id": 1}).status_code == 401


@patch("src.backend.routes.user.save_api_key")
def test_save_user_api_key(mock_save, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    mock_save.return_value = 123

    res = client.post("/user/api-keys/openai", json={"api_key": "sk-test", "name": "Prod Key", "set_active": True})
    assert res.status_code == 200
    assert res.json() == {"message": "API key for openai saved successfully", "key_id": 123}
    mock_save.assert_called_once_with(user_id, "openai", "sk-test", name="Prod Key", set_active=True)


@patch("src.backend.routes.user.delete_api_key")
def test_delete_user_api_key(mock_del_provider, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    res = client.delete("/user/api-keys/openai")
    assert res.status_code == 200
    assert res.json() == {"message": "API keys for openai deleted"}
    mock_del_provider.assert_called_once_with(user_id, "openai")


@patch("src.backend.routes.user.delete_api_key_by_id")
def test_delete_api_key_by_id_route(mock_del_id, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    # Success
    mock_del_id.return_value = True
    res = client.delete("/user/api-keys/id/123")
    assert res.status_code == 200

    # Not found
    mock_del_id.return_value = False
    res = client.delete("/user/api-keys/id/999")
    assert res.status_code == 404


@patch("src.backend.routes.user.set_active_api_key")
def test_activate_api_key(mock_activate, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    # Success
    mock_activate.return_value = True
    res = client.post("/user/api-keys/activate", json={"key_id": 123})
    print("RES:", res.json())
    assert res.status_code == 200

    # Not found
    mock_activate.return_value = False
    res = client.post("/user/api-keys/activate", json={"key_id": 999})
    assert res.status_code == 404


@patch("src.backend.routes.user.get_user_api_keys")
def test_list_user_api_keys(mock_get, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    mock_get.return_value = ["openai", "gemini"]
    res = client.get("/user/api-keys")
    assert res.status_code == 200
    assert res.json() == ["openai", "gemini"]


@patch("src.backend.routes.user.get_all_api_keys")
def test_list_all_api_keys(mock_get_all, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    data = [{"id": 1, "provider": "openai", "name": "Default", "is_active": True}]
    mock_get_all.return_value = data
    res = client.get("/user/api-keys/all")
    assert res.status_code == 200
    assert res.json() == data


@patch("src.backend.routes.user.get_masked_api_keys")
def test_list_masked_api_keys(mock_get_masked, client, db_session):
    user_id = "test_usr"
    create_or_update_user(user_id=user_id, email="u@e.com")
    token = create_access_token({"sub": user_id, "email": "u@e.com"})
    client.cookies.set("access_token", token)

    data = {"openai": "sk-1...ABCD"}
    mock_get_masked.return_value = data
    res = client.get("/user/api-keys/masked")
    assert res.status_code == 200
    assert res.json() == data
