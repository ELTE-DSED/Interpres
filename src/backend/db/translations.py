"""
Translation history and image storage operations.
"""

import json
import os
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import desc, func

from .base import UPLOADS_PATH, get_session
from .models import Translation


def save_image_file(image_data: bytes, original_name: str, user_id: str) -> str:
    """Save image to Vercel Blob (or fallback to uploads directory) and return the path/URL."""
    import vercel_blob

    # Generate unique filename
    ext = Path(original_name).suffix.lower() or ".png"
    filename = f"{user_id}_{uuid.uuid4().hex}{ext}"

    # Check if Vercel Blob is configured correctly
    try:
        # put() will automatically use BLOB_READ_WRITE_TOKEN from env
        resp = vercel_blob.put(filename, image_data, options={"addRandomSuffix": "true"})
        if resp and "url" in resp:
            return resp["url"]
    except Exception as e:
        print(f"[DB] Vercel Blob upload failed or not configured, falling back to local storage: {e}")

    # Fallback to local storage
    filepath = UPLOADS_PATH / filename
    with open(filepath, "wb") as f:
        f.write(image_data)

    return filename  # Return just filename for local storage


def save_translation(
    user_id: str,
    image_name: str,
    image_data: bytes | None,
    ocr_model: str,
    correction_model: str,
    rag_model: str,
    llm_model: str,
    ocr_text: str,
    corrected_text: str,
    rag_context: list[str],
    llm_response: str,
    prompt: str,
    final_prompt: str | None = None,
    note: str | None = None,
) -> int:
    """Save a translation to history and return the ID."""
    # Save image file if provided
    image_path = None
    if image_data:
        image_path = save_image_file(image_data, image_name, user_id)

    # Store rag_context as JSON string
    rag_context_json = json.dumps(rag_context) if rag_context else "[]"

    with get_session() as session:
        translation = Translation(
            user_id=user_id,
            image_name=image_name,
            image_path=image_path,
            ocr_model=ocr_model,
            correction_model=correction_model,
            rag_model=rag_model,
            llm_model=llm_model,
            ocr_text=ocr_text,
            corrected_text=corrected_text,
            rag_context=rag_context_json,
            llm_response=llm_response,
            prompt=prompt,
            final_prompt=final_prompt,
            note=note,
        )
        session.add(translation)
        session.flush()
        return translation.id


def _format_translation(t: Translation) -> dict[str, Any]:
    """Helper to consistently format Translation objects into dictionaries."""
    t_dict = {
        "id": t.id,
        "user_id": t.user_id,
        "image_name": t.image_name,
        "image_path": t.image_path,
        "ocr_model": t.ocr_model,
        "correction_model": t.correction_model,
        "rag_model": t.rag_model,
        "llm_model": t.llm_model,
        "ocr_text": t.ocr_text,
        "corrected_text": t.corrected_text,
        "llm_response": t.llm_response,
        "prompt": t.prompt,
        "final_prompt": t.final_prompt,
        "note": t.note,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "is_shared": getattr(t, "is_shared", False),
        "share_id": str(t.share_id) if getattr(t, "share_id", None) else None,
    }

    try:
        t_dict["rag_context"] = json.loads(t.rag_context) if t.rag_context else []
    except Exception:
        t_dict["rag_context"] = []

    return t_dict


def get_user_translations(user_id: str, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """Get user's translation history, ordered by most recent first."""
    with get_session() as session:
        translations = (
            session.query(Translation)
            .filter(Translation.user_id == user_id)
            .order_by(desc(Translation.created_at))
            .limit(limit)
            .offset(offset)
            .all()
        )

        return [_format_translation(t) for t in translations]


def get_translation(translation_id: int, user_id: str) -> dict[str, Any] | None:
    """Get a specific translation by ID (with user verification)."""
    with get_session() as session:
        t = session.query(Translation).filter(Translation.id == translation_id, Translation.user_id == user_id).first()

        if t:
            return _format_translation(t)
        return None


def delete_translation(translation_id: int, user_id: str) -> bool:
    """Delete a translation and its image file (with user verification)."""
    with get_session() as session:
        t = session.query(Translation).filter(Translation.id == translation_id, Translation.user_id == user_id).first()

        if not t:
            return False

        image_path = t.image_path
        session.delete(t)

        # After successful DB delete (committed by context manager), delete file
        session.flush()

    # Delete the image file if it exists (outside session to avoid rollback issues if file deletion fails)
    if image_path:
        if image_path.startswith("http://") or image_path.startswith("https://"):
            try:
                import vercel_blob

                vercel_blob.delete(image_path)
            except Exception as e:
                print(f"[DB] Warning: Could not delete Vercel Blob image {image_path}: {e}")
        else:
            image_file = UPLOADS_PATH / image_path
            if image_file.exists():
                try:
                    os.remove(image_file)
                except Exception as e:
                    print(f"[DB] Warning: Could not delete local image file {image_path}: {e}")

    return True


def delete_all_translations(user_id: str) -> int:
    """Delete all translations and their image files for a user."""
    with get_session() as session:
        # Get all image paths first
        translations = session.query(Translation).filter(Translation.user_id == user_id).all()
        image_paths = [t.image_path for t in translations if t.image_path]

        # Delete records
        count = session.query(Translation).filter(Translation.user_id == user_id).delete()

    # Delete all image files
    for image_path in image_paths:
        image_file = UPLOADS_PATH / image_path
        if image_file.exists():
            try:
                os.remove(image_file)
            except Exception as e:
                print(f"[DB] Warning: Could not delete image file {image_path}: {e}")

    return count


def get_user_translation_count(user_id: str) -> int:
    """Get total count of user's translations."""
    with get_session() as session:
        return session.query(func.count(Translation.id)).filter(Translation.user_id == user_id).scalar()


def share_translation(translation_id: int, user_id: str) -> str | None:
    """Enable sharing for a translation and return the generated share_id."""
    with get_session() as session:
        t = session.query(Translation).filter(Translation.id == translation_id, Translation.user_id == user_id).first()
        if not t:
            return None

        if not t.is_shared:
            t.is_shared = True
            if not t.share_id:
                t.share_id = uuid.uuid4()
            session.add(t)
            session.flush()

        return str(t.share_id)


def unshare_translation(translation_id: int, user_id: str) -> bool:
    """Disable sharing for a translation."""
    with get_session() as session:
        t = session.query(Translation).filter(Translation.id == translation_id, Translation.user_id == user_id).first()
        if not t:
            return False

        t.is_shared = False
        session.add(t)
        return True


def get_shared_translation(share_id: str) -> dict[str, Any] | None:
    """Get a shared translation by its share_id."""
    try:
        parsed_uuid = uuid.UUID(share_id)
    except ValueError:
        return None

    with get_session() as session:
        t = session.query(Translation).filter(Translation.share_id == parsed_uuid, Translation.is_shared).first()
        if not t:
            return None

        return _format_translation(t)
