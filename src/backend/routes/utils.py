"""
Utility endpoints (health check, file serving).
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from src.backend.db import UPLOADS_PATH

router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


@router.get("/uploads/{filename}")
async def serve_uploaded_image(filename: str):
    """Serve uploaded images."""
    # Sanitize filename to prevent directory traversal
    safe_filename = Path(filename).name
    filepath = UPLOADS_PATH / safe_filename

    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(filepath)
