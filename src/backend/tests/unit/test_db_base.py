import pytest
from unittest.mock import patch, MagicMock
from src.backend.db.base import init_db, get_db, get_session

@patch("src.backend.db.base.Base.metadata.create_all")
@patch("src.backend.db.base.time.sleep")
def test_init_db_success_after_retries(mock_sleep, mock_create_all):
    # Fail 2 times, then succeed
    mock_create_all.side_effect = [Exception("DB Not Ready"), Exception("Still Failing"), None]
    
    init_db()
    
    assert mock_create_all.call_count == 3
    assert mock_sleep.call_count == 2
    # Verify exponential backoff delay scaling (2s -> 3s)
    assert mock_sleep.call_args_list[0][0][0] == 2
    assert mock_sleep.call_args_list[1][0][0] == 3

@patch("src.backend.db.base.Base.metadata.create_all")
@patch("src.backend.db.base.time.sleep")
def test_init_db_total_failure(mock_sleep, mock_create_all):
    # Fail constantly
    mock_create_all.side_effect = Exception("Permanent Failure")
    
    with pytest.raises(Exception, match="Permanent Failure"):
        init_db()
        
    assert mock_create_all.call_count == 10
    assert mock_sleep.call_count == 9
    
@patch("src.backend.db.base.SessionLocal")
def test_get_db_generator(mock_session_maker):
    mock_db = MagicMock()
    mock_session_maker.return_value = mock_db
    
    gen = get_db()
    
    # 1. Fetching first yield retrieves DB and does not close
    db = next(gen)
    assert db == mock_db
    assert mock_db.close.call_count == 0
    
    # 2. Reaching end of generator forces the finally block to execute
    with pytest.raises(StopIteration):
        next(gen)
        
    assert mock_db.close.call_count == 1

@patch("src.backend.db.base.SessionLocal")
def test_get_session_success(mock_session_maker):
    mock_db = MagicMock()
    mock_session_maker.return_value = mock_db
    
    with get_session() as ds:
        assert ds == mock_db
        
    assert mock_db.commit.call_count == 1
    assert mock_db.close.call_count == 1
    assert mock_db.rollback.call_count == 0

@patch("src.backend.db.base.SessionLocal")
def test_get_session_rollback_on_error(mock_session_maker):
    mock_db = MagicMock()
    mock_session_maker.return_value = mock_db
    
    with pytest.raises(ValueError, match="Mock Transaction Failure"):
        with get_session() as ds:
            raise ValueError("Mock Transaction Failure")
            
    assert mock_db.commit.call_count == 0
    assert mock_db.rollback.call_count == 1
    assert mock_db.close.call_count == 1
