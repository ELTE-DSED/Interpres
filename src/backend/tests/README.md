# Backend Testing Architecture

This directory houses the comprehensive test suite for the Interpres internal backend application. Designed around `pytest`, `pytest-asyncio`, and `pytest-mock`, the testing architecture enforces a strict **`>80% minimum coverage target per module`** confirming robust performance metrics across core pipeline interactions, transactional API flows, and native database ORM configurations.

## Tooling & Execution

The test suite actively hooks into an ephemeral, file-based SQLite test instance (`test.db`) eliminating side-effects on the actual production data environments. 

To execute the entire scope and observe explicit coverage mapping, use:

```bash
uv run pytest src/backend/tests --cov=src/backend --cov-report=term-missing
```

## Mocking & Path Resolution

To ensure consistent behavior and reliable patching, the backend codebase uses **absolute imports** starting with the `src.backend` prefix.

### 1. Absolute Imports
Always use the full path when importing internal modules:
```python
# GOOD
from src.backend.db import get_session
from src.backend.services.rag_services import EmbeddingService

# BAD (Can cause double-module loading and failed mocks)
from db import get_session
from ..services.rag_services import EmbeddingService
```

### 2. Patching in Tests
When using `@patch` or `monkeypatch`, always use the **absolute target path**. This ensures that the mock is applied to the exactly loaded module used by the application:
```python
# GOOD
@patch("src.backend.routes.collections.EmbeddingService")
def test_search(mock_service): ...

# BAD (Will likely fail to patch if the app loaded the module via source)
@patch("routes.collections.EmbeddingService")
def test_search(mock_service): ...
```

## Environment Configuration

The `tests/conftest.py` file automatically sets required environment variables for the test session to ensure isolation:
- `UPLOADS_PATH`: Set to `./tests_data/uploads`
- `DATABASE_URL`: Set to `sqlite:///./tests_data/test.db`
- `ENCRYPTION_KEY`: A fixed key for predictable testing of encrypted fields
- `INIT_DB_ON_IMPORT`: Set to `false` to prevent automatic database initialization during module import

## Directory Structure

Tests are structurally categorized into three specific layers isolating logical bounds spanning the FastAPI framework layer downstream into local databases seamlessly:

```
src/backend/tests/
├── api/             # HTTP execution logic (Auth bounds, JSON serialization, Pydantic Schema validations)
├── integration/     # Deep Database mutations (CRUD lifecycles, Relationships, cascades)
├── unit/            # Isolated mock boundaries (Prompt mapping, Text Chunking, AI generator services)
└── conftest.py      # Core shared Pytest fixtures
```

### 1. API Route Coverage (`tests/api/`)

This directory tests exact FastAPI endpoints via Starlette `TestClient`, checking HTTP codes, token header mapping, and nested payload exceptions.

*   **`test_routes_auth.py`**: Executes payload validation, ensuring valid JWT encryptions and token invalidation on logout. 
*   **`test_routes_collections.py`**: A massive integration block verifying RAG document indexing, asynchronous background embedding generation, and unauthorized (`403`/`404`) boundary constraints mapping dynamic LanceDB streams dynamically simulating File I/O edge cases.
*   **`test_routes_jobs.py`**: Focuses on parsing ML processing job histories confirming metadata serializations.
*   **`test_routes_pipeline.py`**: Simulates local Server-Sent Event (SSE) streaming boundaries, tracing Mock asynchronous `Yield` boundaries traversing standard pipeline queues into `BackgroundTasks` properly dropping failed payload schemas natively.
*   **`test_routes_prompts.py`**: Standard CRUD tests executing generic string bindings mapping LLM user specifications.
*   **`test_routes_translations.py`**: Asserts complex filtering capabilities unpacking nested `**kwargs` tracking list comprehension edges gracefully over large datasets.
*   **`test_routes_user.py`**: Manages exact API constraints reading internal profile updates.
*   **`test_routes_utils.py`**: Tracks application structural paths catching 503 internal server crashes natively masking environment checks.

### 2. Database Integration (`tests/integration/`)

Here, raw SQLAlchemy queries are constructed tracking specific ORM relationship limits traversing real localized data interactions natively capturing edge collisions perfectly.

*   **`test_db_api_keys.py`**: Monitors encryption cycles masking plaintext API Keys tracking correct isolation margins preventing accidental leaks across accounts.
*   **`test_db_collections.py`**: Integrates deep data model creations triggering collection relationships across documents seamlessly validating cascade limits natively extending `get_enabled_collections_for_user`.
*   **`test_db_jobs.py`**: Tracks pure ORM atomic state mutations executing pending background tasks.
*   **`test_db_models.py`**: Integration tests for **User accounts** and **Prompt gallery** operations, validating ORM relationships and cascade constraints.
*   **`test_db_translations.py`**: Executes robust iteration trees storing deeply localized document references handling edge mutations accurately.

### 3. Service / Utilities Unit Tests (`tests/unit/`)

This directory wraps deeply implicit `AsyncMock` and `MagicMock` instances shielding the testing logic bypassing active HTTP Modal/OpenAI requests simulating accurate behavior profiles implicitly handling `UnicodeDecodeError` blocks properly. 

*   **`test_db_base.py`**: Traps generalized SQLite Engine lifecycle binds implicitly maintaining database isolation.
*   **`test_services_correction.py`**: Mocks the exact Modal LLM logic tracking grammar updates mapping native text boundaries correctly.
*   **`test_services_event_bus.py`**: In-memory background queue limits bypassing active event buffers perfectly logging asynchronous consumption boundaries without data leaks.
*   **`test_services_interfaces.py`**: Ensures all generalized Service types securely meet interface abstraction requirements explicitly hitting standard Python Protocol bounds.
*   **`test_services_llm.py` & `test_services_rag.py`**: Deep integration mocks covering specific LanceDB schema mapping, handling LLM response deserialization directly capturing exception blocks properly.
*   **`test_services_pipeline.py` & `test_services_skip.py`**: Simulates standard OCR fallback sequences covering native translation jumps traversing implicit node states correctly avoiding loop crashes natively.
*   **`test_utils_text_processing.py`**: Thorough extraction tests for PDF/TXT files, verifying encoding fallbacks (UTF-8/Latin-1) and `pypdf` integration.
*   **`test_utils.py`**: Focuses on the **Text Chunking** algorithm, ensuring correct overlaps and infinite loop prevention.
*   **`test_services.py`**: Unit tests for the **OCR Service Registry**, validating that `get_ocr_service` returns the correct implementation for each model ID and variant.

## Core Fixtures (`conftest.py`)

*   **`engine` / `db_session`**: Configures an ephemeral SQLite context wrapping isolated database `TestClient` routes, unrolling transactions after each test to guarantee absolute independence.
*   **`client`**: Provides a FastAPI `TestClient` with the database dependency overridden to use the test session.
