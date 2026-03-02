from unittest.mock import patch

from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


def test_translations_unauthorized(client):
    """Verify unauthorized bounds."""
    assert client.get("/translations").status_code == 401
    assert client.get("/translations/1").status_code == 401
    assert client.delete("/translations/1").status_code == 401
    assert client.delete("/translations").status_code == 401
    assert client.post("/translations/1/share").status_code == 401
    assert client.post("/translations/1/unshare").status_code == 401


@patch("src.backend.routes.translations.get_user_translations")
@patch("src.backend.routes.translations.get_user_translation_count")
def test_list_translations(mock_count, mock_list, client, db_session):
    user_id = "trans_user"
    create_or_update_user(user_id=user_id, email="t@t.com")
    token = create_access_token({"sub": user_id, "email": "t@t.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Setup mocks
    mock_list.return_value = [
        {
            "id": 1,
            "image_name": "test.png",
            "image_path": "/test/test.png",
            "ocr_model": "mod",
            "correction_model": "mod",
            "llm_model": "mod",
            "rag_model": "mod",
            "ocr_text": "hello",
            "corrected_text": "hello",
            "rag_context": [],
            "llm_response": "bonjour",
            "prompt": "hello trans",
            "final_prompt": "hello trans context",
            "created_at": "2023-01-01T00:00:00Z",
            "is_shared": False,
            "share_id": None,
        }
    ]
    mock_count.return_value = 1

    res = client.get("/translations?limit=10&offset=0")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert len(data["translations"]) == 1
    assert data["translations"][0]["llm_response"] == "bonjour"


@patch("src.backend.routes.translations.get_translation")
def test_get_translation_by_id(mock_get, client, db_session):
    user_id = "trans_user"
    token = create_access_token({"sub": user_id, "email": "t@t.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    mock_get.return_value = {
        "id": 1,
        "image_name": "test.png",
        "image_path": "/test/test.png",
        "ocr_model": "mod",
        "correction_model": "mod",
        "llm_model": "mod",
        "rag_model": "mod",
        "ocr_text": "hello",
        "corrected_text": "hello",
        "rag_context": [],
        "llm_response": "bonjour",
        "prompt": "hello trans",
        "final_prompt": "hello trans context",
        "created_at": "2023-01-01T00:00:00Z",
        "is_shared": False,
        "share_id": None,
    }

    res = client.get("/translations/1")
    assert res.status_code == 200
    assert res.json()["ocr_text"] == "hello"

    mock_get.return_value = None
    res_404 = client.get("/translations/999")
    assert res_404.status_code == 404


@patch("src.backend.routes.translations.delete_translation")
def test_delete_translation(mock_del, client, db_session):
    user_id = "trans_user"
    token = create_access_token({"sub": user_id, "email": "t@t.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    mock_del.return_value = True
    assert client.delete("/translations/1").status_code == 200

    mock_del.return_value = False
    assert client.delete("/translations/999").status_code == 404


@patch("src.backend.routes.translations.delete_all_translations")
def test_delete_all_translations(mock_del_all, client, db_session):
    user_id = "trans_user"
    token = create_access_token({"sub": user_id, "email": "t@t.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    mock_del_all.return_value = 5
    res = client.delete("/translations")
    assert res.status_code == 200
    assert res.json()["count"] == 5


@patch("src.backend.routes.translations.share_translation")
@patch("src.backend.routes.translations.unshare_translation")
def test_share_unshare_endpoints(mock_unshare, mock_share, client, db_session):
    user_id = "trans_user"
    token = create_access_token({"sub": user_id, "email": "t@t.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    mock_share.return_value = "share-123"
    res1 = client.post("/translations/1/share")
    assert res1.status_code == 200
    assert res1.json()["share_id"] == "share-123"

    mock_share.return_value = None
    assert client.post("/translations/999/share").status_code == 404

    mock_unshare.return_value = True
    assert client.post("/translations/1/unshare").status_code == 200

    mock_unshare.return_value = False
    assert client.post("/translations/999/unshare").status_code == 404


@patch("src.backend.routes.translations.get_shared_translation")
def test_get_public_translation(mock_get_shared, client):
    # Public, requires no auth!
    mock_get_shared.return_value = {
        "id": 1,
        "image_name": "test.png",
        "image_path": "/test/test.png",
        "ocr_model": "mod",
        "correction_model": "mod",
        "llm_model": "mod",
        "rag_model": "mod",
        "ocr_text": "hello",
        "corrected_text": "hello",
        "rag_context": [],
        "llm_response": "bonjour",
        "prompt": "hello trans",
        "final_prompt": "hello trans context",
        "created_at": "2023-01-01T00:00:00Z",
        "is_shared": False,
        "share_id": None,
    }

    res = client.get("/public/translations/share-123")
    assert res.status_code == 200
    assert res.json()["ocr_text"] == "hello"

    mock_get_shared.return_value = None
    assert client.get("/public/translations/invalid").status_code == 404
