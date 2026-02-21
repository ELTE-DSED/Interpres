"""
Database module for user storage, encrypted API keys, and translation history.

This package provides a modular interface to PostgreSQL database operations.
All functions are exported from submodules for backward compatibility.
"""

# Base infrastructure
# API key operations
from .api_keys import (
    delete_api_key,
    get_api_key,
    get_masked_api_keys,
    get_user_api_keys,
    save_api_key,
)
from .base import UPLOADS_PATH, init_db

# Collection/Document operations
from .collections import (
    create_collection,
    create_document,
    delete_collection,
    delete_document_record,
    get_collection,
    get_collection_documents,
    get_document,
    get_document_details,
    get_enabled_collections_for_user,
    get_user_collections,
    seed_global_collections,
    update_collection,
    update_document_status,
)

# Job operations
from .jobs import (
    create_job,
    get_job,
    get_user_jobs,
    update_job_status,
)

# Prompt operations
from .prompts import (
    delete_prompt,
    get_prompt,
    get_user_prompts,
    save_prompt,
    update_prompt,
)

# Translation operations
from .translations import (
    delete_all_translations,
    delete_translation,
    get_shared_translation,
    get_translation,
    get_user_translation_count,
    get_user_translations,
    save_image_file,
    save_translation,
    share_translation,
    unshare_translation,
)

# User operations
from .users import (
    create_or_update_user,
    get_user,
)

__all__ = [
    # Base
    "UPLOADS_PATH",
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
    "share_translation",
    "unshare_translation",
    "get_shared_translation",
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
    # Jobs
    "create_job",
    "get_job",
    "get_user_jobs",
    "update_job_status",
]
