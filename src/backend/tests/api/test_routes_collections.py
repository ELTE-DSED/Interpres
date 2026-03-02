from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from src.backend.db.collections import create_collection
from src.backend.db.models import CollectionDocument, VectorCollection
from src.backend.db.users import create_or_update_user
from src.backend.routes.dependencies import create_access_token


def test_collections_unauthorized(client):
    """Ensure unauthenticated users get 401 Unauthorized for collections endpoints."""
    # List collections
    assert client.get("/api/collections/").status_code == 401

    # Get specific collection
    assert client.get(f"/api/collections/{uuid4()}").status_code == 401

    # Create collection
    assert client.post("/api/collections/", json={"name": "Test"}).status_code == 401


def test_collections_authorized_visibility(client, db_session):
    """Ensure users can only see their own private collections via the API."""
    user_a = "api_col_user_a"
    user_b = "api_col_user_b"
    create_or_update_user(user_id=user_a, email="a@example.com")
    create_or_update_user(user_id=user_b, email="b@example.com")

    # User A creates a private collection directly in DB
    col_a_id = create_collection(
        name="User A Private Col", collection_key="user_a_priv", user_id=user_a, scope="private"
    )

    # --- Login as User B ---
    token_b = create_access_token({"sub": user_b, "email": "b@example.com"})
    client.headers["Authorization"] = f"Bearer {token_b}"

    # User B lists collections - should not see User A's
    res_list_b = client.get("/api/collections/")
    assert res_list_b.status_code == 200
    collections_b = res_list_b.json()
    col_names_b = [c["name"] for c in collections_b]
    assert "User A Private Col" not in col_names_b

    # User B tries to fetch User A's specific private collection
    res_get_a = client.get(f"/api/collections/{col_a_id}")
    assert res_get_a.status_code == 403
    assert res_get_a.json()["detail"] == "Not authorized"

    # User B tries to fetch documents from User A's private collection
    res_docs_a = client.get(f"/api/collections/{col_a_id}/documents")
    assert res_docs_a.status_code == 403

    # --- Login as User A ---
    token_a = create_access_token({"sub": user_a, "email": "a@example.com"})
    client.headers["Authorization"] = f"Bearer {token_a}"

    # User A lists collections - should see their own
    res_list_a = client.get("/api/collections/")
    assert res_list_a.status_code == 200
    collections_a = res_list_a.json()
    col_names_a = [c["name"] for c in collections_a]
    assert "User A Private Col" in col_names_a

    # User A fetches their specific private collection
    res_get_a_self = client.get(f"/api/collections/{col_a_id}")
    assert res_get_a_self.status_code == 200
    assert res_get_a_self.json()["name"] == "User A Private Col"


def test_collections_crud(client, db_session):
    """Test full CRUD lifecycle of collections via API."""
    user_id = "crud_user"
    create_or_update_user(user_id=user_id, email="crud@example.com")
    token = create_access_token({"sub": user_id, "email": "crud@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Create Collection
    res_create = client.post("/api/collections/", json={"name": "CRUD Col", "description": "Test"})
    assert res_create.status_code == 200
    col_data = res_create.json()
    assert col_data["name"] == "CRUD Col"
    assert "id" in col_data
    col_id = col_data["id"]

    # Read Collection
    res_get = client.get(f"/api/collections/{col_id}")
    assert res_get.status_code == 200
    assert res_get.json()["name"] == "CRUD Col"

    # Update Collection
    res_update = client.patch(f"/api/collections/{col_id}", json={"name": "Updated Col Name"})
    assert res_update.status_code == 200

    res_get_updated = client.get(f"/api/collections/{col_id}")
    assert res_get_updated.json()["name"] == "Updated Col Name"

    # Delete Collection
    res_delete = client.delete(f"/api/collections/{col_id}")
    assert res_delete.status_code == 200

    # Collection should no longer exist
    res_get_deleted = client.get(f"/api/collections/{col_id}")
    assert res_get_deleted.status_code == 404


def test_collections_global_protection(client, db_session):
    """Ensure global collections cannot be mutated by users."""
    user_id = "global_user"
    create_or_update_user(user_id=user_id, email="g@example.com")
    token = create_access_token({"sub": user_id, "email": "g@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Create a global collection natively
    global_id = create_collection("Global Target", "Global Desc", "global_key", None, "global")

    # Update global collection -> 403
    res_patch = client.patch(f"/api/collections/{global_id}", json={"name": "Hacked Name"})
    assert res_patch.status_code == 403

    # Delete global collection -> 403
    res_delete = client.delete(f"/api/collections/{global_id}")
    assert res_delete.status_code == 403

    # Upload to global collection -> 403
    with patch("src.backend.routes.collections.shutil.copyfileobj"):
        res_upload = client.post(f"/api/collections/{global_id}/documents", files={"file": ("test.txt", b"dummy")})
        assert res_upload.status_code == 403


def test_documents_crud(client, db_session):
    """Test full document workflow uploading and deleting."""
    user_id = "doc_user"
    create_or_update_user(user_id=user_id, email="doc@example.com")
    token = create_access_token({"sub": user_id, "email": "doc@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Create private collection
    res_create = client.post("/api/collections/", json={"name": "Doc Col", "description": "Docs"})
    col_id = res_create.json()["id"]

    # List empty documents
    assert client.get(f"/api/collections/{col_id}/documents").json() == []

    # Invalid extension upload
    res_invalid_upload = client.post(f"/api/collections/{col_id}/documents", files={"file": ("test.png", b"dummy")})
    assert res_invalid_upload.status_code == 400

    # Valid upload
    with (
        patch("src.backend.routes.collections.shutil.copyfileobj"),
        patch("src.backend.routes.collections.BackgroundTasks.add_task") as mock_add_task,
    ):
        res_upload = client.post(
            f"/api/collections/{col_id}/documents", files={"file": ("test.md", b"# Markdown doc\nContent.")}
        )
        assert res_upload.status_code == 200
        doc_data = res_upload.json()
        assert doc_data["filename"] == "test.md"
        assert doc_data["file_type"] == "md"
        doc_id = doc_data["id"]

        # Test BackgroundTask trigger
        assert mock_add_task.called

    # Delete document
    with patch("src.backend.routes.collections.lancedb.connect"):
        res_delete_doc = client.delete(f"/api/collections/{col_id}/documents/{doc_id}")
        assert res_delete_doc.status_code == 200


@patch("src.backend.routes.collections.EmbeddingService")
def test_search_collections(mock_embedding_service, client, db_session):
    """Test standard LanceDB query resolving path on search requests."""
    user_id = "search_user"
    create_or_update_user(user_id=user_id, email="search@example.com")
    token = create_access_token({"sub": user_id, "email": "search@example.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Setup mock
    mock_inst = AsyncMock()
    mock_inst.embed.return_value = [[0.1, 0.2, 0.3]]
    mock_embedding_service.return_value = mock_inst

    with patch("src.backend.routes.collections.lancedb.connect") as mock_lancedb:
        # Prevent any exceptions, fake return tables
        mock_lancedb_inst = mock_lancedb.return_value
        mock_lancedb_inst.table_names.return_value = ["test_col_key"]

        # Fake search
        res = client.post("/api/collections/search", json={"query": "hello world", "limit": 2})
        assert res.status_code == 200


@pytest.mark.asyncio
async def test_embed_document_background():
    """Directly test the async embedding workflow with heavily mocked integration bounds."""
    from src.backend.routes.collections import embed_document_background

    doc_id = str(uuid4())
    file_path = "mock/path/test.txt"

    # Create fake DB models
    mock_coll = VectorCollection(collection_key="mock_collection_key")
    mock_doc = CollectionDocument(id=doc_id, file_type="txt", filename="test.txt", collection=mock_coll)

    # Deep mock configuration
    with (
        patch("src.backend.routes.collections.get_session") as mock_session_ctx,
        patch("src.backend.routes.collections.update_document_status") as mock_update_status,
        patch("src.backend.routes.collections.extract_text_from_file") as mock_extract,
        patch("src.backend.routes.collections.chunk_text") as mock_chunk,
        patch("src.backend.routes.collections.EmbeddingService") as mock_embedding_svc,
        patch("src.backend.routes.collections.lancedb.connect") as mock_lancedb,
        patch("src.backend.routes.collections.os.path.exists") as mock_exists,
        patch("src.backend.routes.collections.os.remove") as mock_remove,
    ):
        # Setup DB Session Mock
        mock_session = MagicMock()
        mock_session_ctx.return_value.__enter__.return_value = mock_session
        mock_query = mock_session.query.return_value.filter.return_value
        mock_query.first.return_value = mock_doc

        # Function mappings
        mock_extract.return_value = "This is a dummy extracted string."
        mock_chunk.return_value = [{"text": "This is a dummy", "index": 0}, {"text": "extracted string", "index": 1}]

        # Async Mocking inner services
        mock_embed_instance = AsyncMock()
        mock_embed_instance.embed.return_value = [[0.1, 0.2], [0.3, 0.4]]
        mock_embedding_svc.return_value = mock_embed_instance

        # Lance DB Mocks
        mock_db_instance = mock_lancedb.return_value
        mock_db_instance.table_names.return_value = []  # Ensure it triggers create_table branch
        mock_table = MagicMock()
        mock_db_instance.create_table.return_value = mock_table

        # Ensure cleanup simulated
        mock_exists.return_value = True

        # RUN the async method natively
        await embed_document_background(doc_id, file_path)

        # Assertions
        mock_extract.assert_called_once()
        mock_chunk.assert_called_once()
        mock_embed_instance.embed.assert_called()
        mock_db_instance.create_table.assert_called_once()

        # Final status must be reported complete
        mock_update_status.assert_any_call(doc_id, "complete", chunk_ids=[f"{doc_id}_0", f"{doc_id}_1"], chunk_count=2)
        mock_remove.assert_called_once_with(file_path)


@pytest.mark.asyncio
async def test_embed_document_background_not_found():
    """Ensure early exit on DB document missing."""
    from src.backend.routes.collections import embed_document_background

    with patch("src.backend.routes.collections.get_session") as mock_session_ctx:
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = None
        await embed_document_background(str(uuid4()), "missing.txt")


def test_collections_crud_edge_cases(client, db_session):
    user_id = str(uuid4())
    create_or_update_user(user_id=user_id, email="edge@test.com")
    token = create_access_token({"sub": user_id, "email": "edge@test.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # Update missing col -> 404
    bad_id = str(uuid4())
    assert client.patch(f"/api/collections/{bad_id}", json={}).status_code == 404

    # Delete missing col -> 404
    assert client.delete(f"/api/collections/{bad_id}").status_code == 404

    # Read missing col -> 404
    assert client.get(f"/api/collections/{bad_id}").status_code == 404

    # Create col to test auth boundaries
    res = client.post("/api/collections/", json={"name": "test"})
    col_id = res.json()["id"]

    # Test ASCII-only sanitization for collection_key
    res_unicode = client.post("/api/collections/", json={"name": "Dèault Test!"})
    assert res_unicode.status_code == 200
    # The internal collection_key should have 'dault' instead of 'dèault'
    collection_obj = (
        db_session.query(VectorCollection).filter(VectorCollection.id == UUID(res_unicode.json()["id"])).first()
    )
    assert "dault" in collection_obj.collection_key
    assert "è" not in collection_obj.collection_key
    assert "!" not in collection_obj.collection_key

    # Login other
    user_id2 = str(uuid4())
    create_or_update_user(user_id=user_id2, email="e2@test.com")
    token2 = create_access_token({"sub": user_id2, "email": "e2@test.com"})
    client.headers["Authorization"] = f"Bearer {token2}"

    # Update other user's col -> 403
    assert client.patch(f"/api/collections/{col_id}", json={}).status_code == 403

    # Delete other user's col -> 403
    assert client.delete(f"/api/collections/{col_id}").status_code == 403


def test_documents_crud_edge_cases(client, db_session):
    user_id = str(uuid4())
    create_or_update_user(user_id=user_id, email="dedge@test.com")
    token = create_access_token({"sub": user_id, "email": "dedge@test.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    bad_id = str(uuid4())

    # Upload missing col 404
    assert client.post(f"/api/collections/{bad_id}/documents", files={"file": ("t.txt", b"x")}).status_code == 404
    # List missing col 404
    assert client.get(f"/api/collections/{bad_id}/documents").status_code == 404
    # Delete missing col 404
    assert client.delete(f"/api/collections/{bad_id}/documents/{str(uuid4())}").status_code == 404

    res = client.post("/api/collections/", json={"name": "test"})
    col_id = res.json()["id"]

    # Trigger Exception on save file natively reaching delete_document_record Branch
    with patch("src.backend.routes.collections.shutil.copyfileobj", side_effect=Exception("Copy block fail")):
        assert client.post(f"/api/collections/{col_id}/documents", files={"file": ("t.txt", b"x")}).status_code == 500

    # Upload success
    with patch("src.backend.routes.collections.shutil.copyfileobj"):
        doc_id = client.post(f"/api/collections/{col_id}/documents", files={"file": ("t.txt", b"x")}).json()["id"]

    # Login other user
    user_id2 = str(uuid4())
    create_or_update_user(user_id=user_id2, email="dedge2@test.com")
    token2 = create_access_token({"sub": user_id2, "email": "dedge2@test.com"})
    client.headers["Authorization"] = f"Bearer {token2}"

    # Upload other user col 403
    assert client.post(f"/api/collections/{col_id}/documents", files={"file": ("t.txt", b"x")}).status_code == 403
    assert client.get(f"/api/collections/{col_id}/documents").status_code == 403
    assert client.delete(f"/api/collections/{col_id}/documents/{doc_id}").status_code == 403


@pytest.mark.asyncio
async def test_embed_document_background_edge_cases(db_session, tmp_path):
    import src.backend.routes.collections as col_module
    from src.backend.db.models import CollectionDocument, VectorCollection
    from src.backend.routes.collections import embed_document_background

    col_module.LANCEDB_PATH = str(tmp_path / "lancedb_data")

    doc_id = uuid4()
    # No collection -> missing collection info
    mock_doc = CollectionDocument(id=doc_id, file_type="txt", filename="test.txt", collection=None)

    with (
        patch("src.backend.routes.collections.get_session") as mock_session_ctx,
        patch("src.backend.routes.collections.update_document_status") as mock_update_status,
    ):
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_doc

        await embed_document_background(str(doc_id), "mock.txt")
        mock_update_status.assert_called_with(str(doc_id), "failed", error_message="Missing collection info")

    # Valid doc, but empty text -> chunk_count 0
    mock_coll = VectorCollection(collection_key="mock_k")
    mock_doc.collection = mock_coll
    with (
        patch("src.backend.routes.collections.get_session") as mock_session_ctx,
        patch("src.backend.routes.collections.update_document_status") as mock_update_status,
        patch("src.backend.routes.collections.extract_text_from_file", return_value=""),
    ):
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_doc

        await embed_document_background(str(doc_id), "mock.txt")
        # Now asserts 'failed' instead of 'complete'
        mock_update_status.assert_any_call(
            str(doc_id),
            "failed",
            chunk_ids=[],
            chunk_count=0,
            error_message="No extractable text found. If this is a scanned PDF, please convert it to text first.",
        )

    # Valid doc, text extracted, but exception during embed -> failed status
    with (
        patch("src.backend.routes.collections.get_session") as mock_session_ctx,
        patch("src.backend.routes.collections.update_document_status") as mock_update_status,
        patch("src.backend.routes.collections.extract_text_from_file", return_value="Some text"),
        patch("src.backend.routes.collections.EmbeddingService") as mock_embed,
    ):
        mock_embed.return_value.embed = AsyncMock(side_effect=Exception("Embed crash"))
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_doc

        await embed_document_background(str(doc_id), "mock.txt")
        mock_update_status.assert_any_call(str(doc_id), "failed", error_message="Embed crash")

    # Test existing table logic
    with (
        patch("src.backend.routes.collections.get_session") as mock_session_ctx,
        patch("src.backend.routes.collections.extract_text_from_file", return_value="Text blocks."),
        patch("src.backend.routes.collections.EmbeddingService") as mock_embed,
        patch("src.backend.routes.collections.lancedb.connect") as mock_db,
    ):
        mock_embed.return_value.embed = AsyncMock(return_value=[[0.1, 0.2]])
        mock_session = mock_session_ctx.return_value.__enter__.return_value
        mock_session.query.return_value.filter.return_value.first.return_value = mock_doc

        mock_db_inst = mock_db.return_value
        mock_db_inst.table_names.return_value = ["mock_k"]  # Trigger open_table block
        mock_table = MagicMock()
        mock_db_inst.open_table.return_value = mock_table

        await embed_document_background(str(doc_id), "mock.txt")
        mock_db_inst.open_table.assert_called_with("mock_k")
        mock_table.add.assert_called()


def test_search_collections_edge_cases(client, db_session, tmp_path):
    import src.backend.routes.collections as col_module

    col_module.LANCEDB_PATH = str(tmp_path / "lancedb_data")
    user_id = str(uuid4())
    create_or_update_user(user_id=user_id, email="se@test.com")
    token = create_access_token({"sub": user_id, "email": "se@test.com"})
    client.headers["Authorization"] = f"Bearer {token}"

    # 1. Embed exception 503
    create_collection(
        name="My Enabled", description="Desc", collection_key="enable_k", user_id=user_id, scope="private"
    )

    with (
        patch("src.backend.routes.collections.lancedb.connect") as mock_db,
        patch("src.backend.services.rag_services.EmbeddingService.embed", new_callable=AsyncMock) as mock_embed_method,
    ):
        mock_db_inst = mock_db.return_value
        mock_embed_method.side_effect = Exception("Down")

        res = client.post("/api/collections/search", json={"query": "test"})
        assert res.status_code == 503

        # 2. Return none on empty collections/crashing tables
        mock_embed_method.side_effect = None
        mock_embed_method.return_value = [[0.1]]

        mock_db_inst.table_names.return_value = ["enable_k"]
        mock_table = MagicMock()
        mock_table.search.return_value.limit.return_value.to_list.side_effect = Exception("LanceDB Crash")
        mock_db_inst.open_table.return_value = mock_table

        res = client.post("/api/collections/search", json={"query": "test"})
        assert res.status_code == 200
        assert res.json() == []
