"""
Text processing utilities.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


def extract_text_from_file(file_path: str, file_type: str) -> str:
    """Extract text content from a file based on its type."""
    file_type = file_type.lower()

    if file_type in ("txt", "md"):
        try:
            with open(file_path, encoding="utf-8") as f:
                return f.read()
        except UnicodeDecodeError:
            # Retry with fallback encoding
            with open(file_path, encoding="latin-1") as f:
                return f.read()

    elif file_type == "pdf":
        try:
            import pypdf

            text_parts = []
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("pypdf not installed. Falling back to basic text extraction.")
            # Fallback: try to read as text (unlikely to work well for PDF but safe fallback)
            try:
                with open(file_path, "rb") as f:
                    return f.read().decode("utf-8", errors="ignore")
            except Exception:
                return ""
        except Exception as e:
            logger.error(f"Error extracting PDF text: {e}")
            return ""

    return ""


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[dict[str, Any]]:
    """
    Split text into overlapping chunks for embedding.

    Returns list of dicts with 'text' and 'start_char' keys.
    """
    if not text or not text.strip():
        return []

    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = start + chunk_size

        # Try to break at sentence/paragraph boundaries
        if end < text_len:
            # Look for good break points
            # Prioritize paragraph breaks, then sentence breaks
            for sep in ["\n\n", "\n", ". ", "? ", "! "]:
                last_break = text.rfind(sep, start, end)
                # Ensure we don't break too early (at least 50% capacity)
                if last_break > start + (chunk_size // 2):
                    end = last_break + len(sep)
                    break

        chunk_text_content = text[start:end].strip()
        if chunk_text_content:
            chunks.append({"text": chunk_text_content, "start_char": start})

        # Move start with overlap
        # If we reached end of text, ensure we stop
        if end >= text_len:
            break

        new_start = end - overlap
        if new_start <= start:
            # Safety: Ensure we always move forward at least 1 character
            # otherwise we might get stuck in an infinite loop if overlap >= chunk_size
            start = start + 1
        else:
            start = new_start

        if start < 0:
            start = 0

    return chunks
