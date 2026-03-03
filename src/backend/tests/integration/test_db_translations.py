from unittest.mock import patch

from src.backend.db.translations import (
    delete_all_translations,
    delete_translation,
    get_shared_translation,
    get_translation,
    get_user_translation_count,
    get_user_translations,
    save_translation,
    share_translation,
    unshare_translation,
)
from src.backend.db.users import create_or_update_user


def test_translation_crud_operations(db_session):
    """Test full CRUD lifecycle for Translations in the database."""
    user_id = "trans_user_1"
    create_or_update_user(user_id=user_id, email="trans1@example.com")

    # 1. Create a translation
    ocr_text = "Salve mundi"
    translated_text = "Hello world"

    trans_id = save_translation(
        user_id=user_id,
        image_name="test.png",
        image_data=None,  # Mock image write
        ocr_model="test-ocr",
        correction_model="test-corr",
        rag_model="test-rag",
        llm_model="test-llm",
        ocr_text=ocr_text,
        corrected_text=ocr_text,
        rag_context=[],
        llm_response=translated_text,
        prompt="Translate this",
        note="Good translation",
    )
    assert trans_id is not None

    # 2. Get translation
    fetched_trans = get_translation(trans_id, user_id)
    assert fetched_trans is not None
    assert fetched_trans["ocr_text"] == ocr_text
    assert fetched_trans["llm_response"] == translated_text

    # 3. List user translations
    user_translations = get_user_translations(user_id)
    assert len(user_translations) == 1
    assert user_translations[0]["id"] == trans_id

    # 4. Share the translation
    share_id = share_translation(trans_id, user_id)
    assert share_id is not None

    unshared = unshare_translation(trans_id, user_id)
    assert unshared is True

    # 5. Delete translation
    deleted = delete_translation(trans_id, user_id)
    assert deleted is True

    # Verify deletion
    assert get_translation(trans_id, user_id) is None
    assert len(get_user_translations(user_id)) == 0


def test_translation_privacy_isolation(db_session):
    """Test that users cannot access or modify each other's translations."""
    user_a = "trans_user_a"
    user_b = "trans_user_b"
    create_or_update_user(user_id=user_a, email="trans_a@example.com")
    create_or_update_user(user_id=user_b, email="trans_b@example.com")

    # User A creates translation
    trans_id = save_translation(
        user_id=user_a,
        image_name="test.png",
        image_data=None,
        ocr_model="-",
        correction_model="-",
        rag_model="-",
        llm_model="-",
        ocr_text="Test",
        corrected_text="Test",
        rag_context=[],
        llm_response="Test",
        prompt="Test",
    )

    # User B tries to fetch it
    assert get_translation(trans_id, user_b) is None
    assert len(get_user_translations(user_b)) == 0

    # User B tries to share User A's translation
    assert share_translation(trans_id, user_b) is None

    # User B tries to delete User A's translation
    assert delete_translation(trans_id, user_b) is False

    # Verify User A's translation is unharmed
    safe_trans = get_translation(trans_id, user_a)
    assert safe_trans is not None
    assert safe_trans["llm_response"] == "Test"


def test_translation_image_and_bulk_deletion(db_session):
    """Test saving image files, fetching translation counts, and bulk deletion."""
    user_id = "trans_user_bulk"
    create_or_update_user(user_id=user_id, email="bulk@example.com")

    # Save a translation with actual image data to trigger file saving
    # Force local fallback by mocking vercel_blob.put to throw an exception
    with patch("vercel_blob.put", side_effect=Exception("Force local storage fallback")):
        trans_id = save_translation(
            user_id=user_id,
            image_name="my_document.jpg",
            image_data=b"fake_image_bytes",
            ocr_model="-",
            correction_model="-",
            rag_model="-",
            llm_model="-",
            ocr_text="-",
            corrected_text="-",
            rag_context=["ctx_a", "ctx_b"],
            llm_response="-",
            prompt="-",
        )

    # Verify count is 1
    assert get_user_translation_count(user_id) == 1

    # Verify it was saved with an image path
    trans = get_translation(trans_id, user_id)
    assert trans["image_path"] is not None
    assert trans["image_path"].endswith(".jpg")

    # Execute bulk deletion (which also attempts to delete the mocked file)
    with patch("src.backend.db.translations.os.remove") as mock_remove:
        count = delete_all_translations(user_id)
        assert count == 1
        assert mock_remove.call_count == 1

    # Verify count is 0
    assert get_user_translation_count(user_id) == 0


def test_translation_shared_retrieval(db_session):
    """Test the shared endpoint logic parsing logic."""
    user_id = "trans_user_share"
    create_or_update_user(user_id=user_id, email="share@example.com")

    trans_id = save_translation(
        user_id=user_id,
        image_name="s.png",
        image_data=None,
        ocr_model="",
        correction_model="",
        rag_model="",
        llm_model="",
        ocr_text="",
        corrected_text="",
        rag_context=[],
        llm_response="Shared!",
        prompt="",
    )

    # Enable sharing
    share_id = share_translation(trans_id, user_id)

    # Retrieve it
    shared = get_shared_translation(share_id)
    assert shared is not None
    assert shared["llm_response"] == "Shared!"

    # Try invalid parsing
    assert get_shared_translation("invalid_uuid_string") is None

    # Try getting an unshared or invalid uuid
    unshare_translation(trans_id, user_id)
    assert get_shared_translation(share_id) is None


def test_translation_format_exception(db_session):
    """Test the formatting exception block for corrupted rag_context json."""
    user_id = "trans_user_err"
    create_or_update_user(user_id=user_id, email="err2@example.com")

    trans_id = save_translation(
        user_id=user_id,
        image_name="e.png",
        image_data=None,
        ocr_model="",
        correction_model="",
        rag_model="",
        llm_model="",
        ocr_text="",
        corrected_text="",
        rag_context=["valid"],
        llm_response="",
        prompt="",
    )

    with patch("src.backend.db.translations.json.loads") as mock_loads:
        mock_loads.side_effect = Exception("Corrupted Context")

        fetched = get_translation(trans_id, user_id)
        assert fetched["rag_context"] == []  # Falls back to empty list
