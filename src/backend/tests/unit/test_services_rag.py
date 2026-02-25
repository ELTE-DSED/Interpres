import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from src.backend.services.rag_services import (
    RAGService,
    get_rag_service,
    get_user_collection_names,
)
from src.backend.services.skip_service import SkipService

# Reset RAG db singleton for isolation if needed across tests
@pytest.fixture(autouse=True)
def reset_rag_singleton():
    import src.backend.services.rag_services as r
    r._db_instance = None
    yield
    r._db_instance = None

@patch("src.backend.services.rag_services.lancedb.connect")
def test_rag_get_db(mock_connect):
    srv = RAGService()
    
    # Init 1st time
    db1 = srv._get_db()
    
    # 2nd time should use cached singleton
    db2 = srv._get_db()
    
    assert db1 is db2
    mock_connect.assert_called_once()

@pytest.mark.asyncio
async def test_rag_retrieve_empty_queries():
    srv = RAGService()
    res = await srv.retrieve(["   ", ""])
    assert res == []

@pytest.mark.asyncio
@patch("src.backend.services.rag_services.lancedb.connect")
async def test_rag_retrieve_embed_fails(mock_connect):
    srv = RAGService()
    with patch.object(srv.embedding_service, "embed", new_callable=AsyncMock) as mock_embed:
        mock_embed.return_value = []
        res = await srv.retrieve(["hello"])
        assert res == []

@pytest.mark.asyncio
@patch("src.backend.services.rag_services.lancedb.connect")
async def test_rag_retrieve_success(mock_connect):
    srv = RAGService()
    
    # Setup mocks for external modal services
    with patch.object(srv.embedding_service, "embed", new_callable=AsyncMock) as mock_embed, \
         patch.object(srv.reranking_service, "rerank", new_callable=AsyncMock) as mock_rerank:
        
        # 1. Provide fake embeddings
        mock_embed.return_value = [[0.1, 0.2]]
        
        # 2. Setup LanceDB mock
        mock_db = MagicMock()
        mock_connect.return_value = mock_db
        mock_db.table_names.return_value = ["latin_dictionary", "custom_collection"]
        
        # Setup table search results
        mock_table_dict = MagicMock()
        mock_table_dict.search.return_value.limit.return_value.to_list.return_value = [
            {"text": "Dict1", "source": "srcA", "_distance": 0.1},
            {"text": "Dict1", "source": "srcB", "_distance": 0.5} # Duplicate text, worse distance
        ]
        
        mock_table_custom = MagicMock()
        mock_table_custom.search.return_value.limit.return_value.to_list.return_value = [
            {"text": "Custom1", "source": "srcC", "_distance": 0.2}
        ]
        
        def open_table_side_effect(name):
            if name == "latin_dictionary":
                return mock_table_dict
            if name == "custom_collection":
                return mock_table_custom
            raise Exception("Bad table")
            
        mock_db.open_table.side_effect = open_table_side_effect
        
        # 3. Setup reranking mock returning the deduped list
        # We expect 2 items deduped because Dict1 has duplicate text!
        mock_rerank.return_value = [
            {"text": "Dict1", "source": "srcA", "table": "latin_dictionary", "distance": 0.1},
            {"text": "Custom1", "source": "srcC", "table": "custom_collection", "distance": 0.2}
        ]
        
        res = await srv.retrieve(["hello query"], ["latin_dictionary", "custom_collection"])
        
        # Check Final Length
        assert len(res) == 2
        
        # Check deduplication occurred correctly before reranking
        mock_rerank.assert_called_once()
        args = mock_rerank.call_args[0]
        assert args[0] == "hello query"
        candidates = args[1]
        assert len(candidates) == 2 # Deduped! Dict1 appears only once!

@pytest.mark.asyncio
@patch("src.backend.services.rag_services.lancedb.connect")
async def test_rag_retrieve_search_exception(mock_connect):
    srv = RAGService()
    
    with patch.object(srv.embedding_service, "embed", new_callable=AsyncMock) as mock_embed:
        mock_embed.return_value = [[0.1]]
        
        mock_db = MagicMock()
        mock_connect.return_value = mock_db
        mock_db.table_names.return_value = ["tableA"]
        
        # Force exception inside table opening / search
        mock_db.open_table.side_effect = Exception("DB corrupt")
        
        # Should catch gracefully and return empty
        res = await srv.retrieve(["q"], ["tableA"])
        assert res == []

def test_get_rag_service():
    assert isinstance(get_rag_service("skip"), SkipService)
    assert isinstance(get_rag_service("lancedb"), RAGService)
    with pytest.raises(ValueError):
        get_rag_service("invalid")

@patch("src.backend.services.rag_services.get_enabled_collections_for_user")
def test_get_user_collection_names(mock_db_call):
    mock_db_call.return_value = [{"collection_key": "latin_dictionary"}]
    res = get_user_collection_names("user123")
    assert res == ["latin_dictionary"]
    mock_db_call.assert_called_once_with("user123")
