import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Mock environment variables BEFORE any app imports
os.environ["UPLOADS_PATH"] = "./tests_data/uploads"
os.environ["ENCRYPTION_KEY"] = "FqL-zGkP7rX5mW3T9yH1vN8cJ2bA0sE6uI4oD_gQxVk="
os.environ["INIT_DB_ON_IMPORT"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./tests_data/test.db"

from src.backend.db.base import Base, get_db, engine, SessionLocal


@pytest.fixture(scope="function")
def db_session():
    """Provides a fresh database session for each test."""
    # Create all tables in the test database
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        # Drop all tables after the test runs
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db_session):
    """Provides a FastAPI TestClient with the database dependency overridden."""
    from src.backend.main import app
    def override_get_db():
        try:
            yield db_session
        finally:
            pass  # The session is closed by the db_session fixture

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    
    # Restore normal dependencies after the test
    app.dependency_overrides.clear()
