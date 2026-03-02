"""
Shared database infrastructure and initialization.

This module contains the core database configuration, encryption utilities,
and schema initialization using SQLAlchemy.
"""

import logging
import os
import time
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .models import Base

load_dotenv()

logger = logging.getLogger(__name__)

# Assets directory
UPLOADS_PATH = Path(os.getenv("UPLOADS_PATH"))
UPLOADS_PATH.mkdir(parents=True, exist_ok=True)

# Encryption key
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")


def get_fernet():
    """Get Fernet instance for encryption/decryption."""
    return Fernet(ENCRYPTION_KEY.encode() if isinstance(ENCRYPTION_KEY, str) else ENCRYPTION_KEY)


# Database Setup
DATABASE_URL = os.getenv("DATABASE_URL")

# Create Engine
engine = create_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,  # Test connection liveness upon checkout
    pool_recycle=300,    # Recycle connections older than 5 minutes to prevent EOF drops by proxy/DB
)

# Session Factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize the database schema."""
    logger.info("Initializing database schema...")
    max_retries = 10
    retry_delay = 2

    for attempt in range(max_retries):
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Database schema initialized successfully.")
            return
        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(
                    f"Database connection failed (attempt {attempt + 1}/{max_retries}). "
                    f"Retrying in {retry_delay}s... Error: {e}"
                )
                time.sleep(retry_delay)
                # Cap delay at 10s
                retry_delay = min(retry_delay * 1.5, 10)
            else:
                logger.error(f"Error initializing database after {max_retries} attempts: {e}")
                raise e


def get_db():
    """Dependency for FastAPI to get DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Context manager for standalone DB access (CRUD modules, background tasks).
# Route handlers use get_db() dependency injection instead.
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
