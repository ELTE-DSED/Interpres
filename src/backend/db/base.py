"""
Shared database infrastructure and initialization.

This module contains the core database configuration, encryption utilities,
and schema initialization using SQLAlchemy.
"""

import logging
import os
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .models import Base

load_dotenv()

logger = logging.getLogger(__name__)

# Uploads directory
UPLOADS_DIR = Path(__file__).parent.parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

# Encryption key
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", Fernet.generate_key().decode())


def get_fernet():
    """Get Fernet instance for encryption/decryption."""
    return Fernet(ENCRYPTION_KEY.encode() if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY)


# Database Setup
POSTGRES_USER = os.getenv("POSTGRES_USER", "interpres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "interpres_secret")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "interpres")

DATABASE_URL = os.getenv(
    "DATABASE_URL", f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)

# Create Engine
engine = create_engine(DATABASE_URL, echo=False)

# Session Factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize the database schema."""
    logger.info("Initializing database schema...")
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database schema initialized successfully.")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        raise e


def get_db():
    """Dependency for FastAPI to get DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# For direct usage in CRUD functions (legacy compat)
# We recommend using dependency injection (get_db) in routes,
# but for internal calls we can use context manager.
from contextlib import contextmanager  # noqa: E402


@contextmanager
def get_session():
    """Context manager for DB session."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Initialize on import (optional, but keeps current behavior)
if os.getenv("INIT_DB_ON_IMPORT", "true").lower() == "true":
    # Wrap in try-except to avoid failure during build/test without DB
    try:
        init_db()
    except Exception as e:
        logger.warning(f"Could not initialize DB on import: {e}")
