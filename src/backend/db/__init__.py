"""
Database module for user storage, encrypted API keys, and translation history.

This package provides a modular interface to SQLite database operations.
All functions are exported from submodules for backward compatibility.
"""
# Base infrastructure
from .base import UPLOADS_DIR, init_db

# User operations
from .users import (
    get_user,
    create_or_update_user,
)

# API key operations
from .api_keys import (
    save_api_key,
    get_api_key,
    get_user_api_keys,
    get_masked_api_keys,
    delete_api_key,
)

# Translation operations
from .translations import (
    save_image_file,
    save_translation,
    get_user_translations,
    get_translation,
    delete_translation,
    delete_all_translations,
    get_user_translation_count,
)

# Prompt operations
from .prompts import (
    save_prompt,
    get_user_prompts,
    get_prompt,
    update_prompt,
    delete_prompt,
)

# Collection/Document operations
from .collections import (
    create_collection,
    get_user_collections,
    get_enabled_collections_for_user,
    get_collection,
    update_collection,
    delete_collection,
    create_document,
    get_collection_documents,
    get_document,
    get_document_details,
    update_document_status,
    delete_document_record,
    seed_global_collections,
)

__all__ = [
    # Base
    "UPLOADS_DIR",
    "init_db",
    # Users
    "get_user",
    "create_or_update_user",
    # API Keys
    "save_api_key",
    "get_api_key",
    "get_user_api_keys",
    "get_masked_api_keys",
    "delete_api_key",
    # Translations
    "save_image_file",
    "save_translation",
    "get_user_translations",
    "get_translation",
    "delete_translation",
    "delete_all_translations",
    "get_user_translation_count",
    # Prompts
    "save_prompt",
    "get_user_prompts",
    "get_prompt",
    "update_prompt",
    "delete_prompt",
    # Collections
    "create_collection",
    "get_user_collections",
    "get_enabled_collections_for_user",
    "get_collection",
    "update_collection",
    "delete_collection",
    "create_document",
    "get_collection_documents",
    "get_document",
    "get_document_details",
    "update_document_status",
    "delete_document_record",
    "seed_global_collections",
]
