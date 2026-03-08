# Interpres -- Use Case Specification

Derived from all backend routes and frontend pages in the actual codebase.

---

## Actors

| Actor | Description |
|-------|-------------|
| Scholar (authenticated) | A registered user who has completed Google OAuth login. Can access all protected features. |
| Visitor (unauthenticated) | An anonymous user. Can only view the landing page and shared translations. |


---

### 📦 Authentication

## UC-01: Authenticate via Google OAuth

- **Actor**: Visitor
- **Precondition**: User has a Google account.
- **Main flow**:
  1. Visitor clicks "Sign In" on the frontend.
  2. Frontend redirects to `GET /auth/login`.
  3. Backend redirects to Google OAuth consent screen.
  4. User approves access on Google.
  5. Google redirects to `GET /auth/callback?code=...`.
  6. Backend exchanges code for user info (email, name, picture).
  7. Backend creates or updates user record in PostgreSQL.
  8. Backend generates a JWT and redirects to `/auth/callback?token=<JWT>`.
  9. Frontend stores JWT in localStorage.
- **Postcondition**: Visitor becomes a Scholar with an active session.
- **Includes**: ---
- **Related route**: `GET /auth/login`, `GET /auth/callback`

## UC-02: View Profile

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Main flow**:
  1. Frontend calls `GET /auth/me`.
  2. Backend returns user id, email, name, picture, and API key summary.
- **Postcondition**: Profile data displayed.
- **Related route**: `GET /auth/me`

## UC-03: Log Out

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Main flow**:
  1. Scholar clicks "Log Out".
  2. Frontend removes JWT from localStorage.
  3. Frontend redirects to landing page.
- **Postcondition**: Scholar becomes a Visitor.
- **Related route**: `GET /auth/logout` (server-side redirect, token clearing is client-side)

---

### 📦 Translation Pipeline

## UC-04: Translate Manuscript (Single)

- **Actor**: Scholar
- **Precondition**: Authenticated. At least one LLM API key configured.
- **Main flow**:
  1. Scholar uploads a manuscript image on the Scriptorium page.
  2. Scholar selects pipeline configuration (OCR model, correction model, RAG toggle, LLM model, prompt, collections).
  3. Frontend calls `POST /api/pipeline/start` with image and config.
  4. Backend creates a Job record (status=queued) and returns the job ID.
  5. Frontend connects to `GET /api/pipeline/stream/{job_id}` (SSE).
  6. Backend executes the pipeline in background and emits SSE events.
  7. Frontend displays results progressively (OCR text, corrected text, RAG context, translation).
- **Postcondition**: Translation result displayed and saved to history.
- **Includes**: UC-05 (Perform OCR), UC-06 (Correct Text), UC-07 (Retrieve Context), UC-08 (Generate Translation)
- **Related routes**: `POST /api/pipeline/start`, `GET /api/pipeline/stream/{job_id}`

## UC-05: Perform OCR

- **Actor**: System (part of pipeline)
- **Precondition**: OCR model selected (not "skip").
- **Main flow**:
  1. Backend sends image to Modal OCR service (`process(image)`).
  2. Modal returns extracted text lines.
  3. Backend streams `ocr_chunk` events to frontend.
- **Postcondition**: Raw OCR text available for next stages.
- **Note**: Skippable. If skipped, pipeline proceeds directly to LLM with image only.
- **Models**: PaddleOCR, TrOCR-Tridis, TrOCR-Medieval (multiple variants), Qwen2-VL

## UC-06: Correct Text

- **Actor**: System (part of pipeline)
- **Precondition**: OCR enabled and correction model selected (not "skip").
- **Main flow**:
  1. Backend sends OCR lines to Modal CorrectionService (`correct(lines)`).
  2. Modal returns corrected lines.
  3. Backend streams `correction_chunk` events to frontend.
- **Postcondition**: Corrected text available.
- **Note**: Skippable. Requires OCR to be active.
- **Models**: ByT5 (default: wnkh/interpres-ocr-correction)

## UC-07: Retrieve Context via RAG

- **Actor**: System (part of pipeline)
- **Precondition**: OCR enabled, RAG model selected (not "skip"), at least one collection selected.
- **Main flow**:
  1. Backend sends queries (OCR text + corrected text) to Modal EmbeddingService (`embed(queries)`).
  2. Backend performs multi-query vector search across selected LanceDB tables (top-50 per table).
  3. Backend deduplicates results by text content.
  4. Backend sends candidates to Modal RerankingService (`rerank(query, candidates)`).
  5. Backend returns top-10 scored results.
  6. Backend streams `rag_chunk` events to frontend.
- **Postcondition**: Contextual references available for LLM prompt.
- **Note**: Skippable. Requires OCR to be active.

## UC-08: Generate Translation

- **Actor**: System (part of pipeline)
- **Precondition**: LLM model selected (always required).
- **Main flow**:
  1. Backend assembles structured prompt: user prompt + OCR text + corrected text + dictionary matches + parallel text matches.
  2. Backend sends prompt (+ image if available) to LLM provider (Gemini or GPT).
  3. LLM returns JSON `{translation, note}`.
  4. Backend parses JSON and streams `llm_chunk` events to frontend.
- **Postcondition**: Final translation and scholarly note produced.
- **Note**: Cannot be skipped. Requires user's API key for chosen provider.
- **Models**: Gemini (multiple variants), OpenAI GPT (multiple variants)

## UC-09: Get Available Models

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Main flow**:
  1. Frontend calls `GET /api/pipeline/models`.
  2. Backend returns all available models grouped by pipeline stage (OCR, correction, RAG, LLM).
- **Postcondition**: Model options displayed in pipeline configuration UI.
- **Related route**: `GET /api/pipeline/models`

---

### 📦 Batch Processing

## UC-10: Run Batch Job

- **Actor**: Scholar
- **Precondition**: Authenticated. At least one LLM API key configured.
- **Main flow**:
  1. Scholar uploads multiple manuscript images on the Scriptorium page.
  2. Scholar selects pipeline configuration and prompt.
  3. Frontend calls `POST /api/jobs/batch` with files and config.
  4. Backend creates a Job record and starts background batch processing.
  5. Each file is processed through the full pipeline sequentially.
  6. Results are saved individually to translation history.
  7. Job progress is updated in the database.
- **Postcondition**: All images processed and results saved.
- **Includes**: UC-04 (per file)
- **Related route**: `POST /api/jobs/batch`

## UC-11: View Batch Job Status

- **Actor**: Scholar
- **Precondition**: Authenticated. A batch job exists.
- **Main flow**:
  1. Frontend calls `GET /api/jobs/{job_id}`.
  2. Backend returns job status, progress, and partial results.
- **Postcondition**: Job progress displayed.
- **Related route**: `GET /api/jobs/{job_id}`

## UC-12: List Batch Jobs

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Main flow**:
  1. Frontend calls `GET /api/jobs`.
  2. Backend returns the 5 most recent jobs for the user.
- **Postcondition**: Job list displayed on the Jobs page.
- **Related route**: `GET /api/jobs`

## UC-13: Delete / Cancel Batch Job

- **Actor**: Scholar
- **Precondition**: Authenticated. A job exists and belongs to the user.
- **Main flow**:
  1. Scholar clicks "Delete" on a job (any state: running, completed, or failed).
  2. Frontend calls `DELETE /api/jobs/{job_id}`.
  3. Backend verifies ownership and hard-deletes the job record.
  4. If the job was still running, the background task detects the missing record and stops.
- **Postcondition**: Job permanently removed from the database.
- **Related route**: `DELETE /api/jobs/{job_id}`

## UC-26: Filter Jobs by Status

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Main flow**:
  1. Scholar selects a status tab (All, Running, Completed, Failed, Cancelled) on the Jobs page.
  2. Frontend filters the displayed list based on the `status` attribute of the job records.
- **Postcondition**: Dashboard view updated to show only jobs matching the selected status.

## UC-27: Bulk Job Management (Expunge)

- **Actor**: Scholar
- **Precondition**: Authenticated. Multiple jobs selected.
- **Main flow**:
  1. Scholar selects multiple jobs using "Select All" or individual checkboxes.
  2. Scholar clicks "Expunge" or "Delete" (Bulk).
  3. Frontend issues multiple `DELETE /api/jobs/{job_id}` requests, one for each selected job.
  4. Backend removes the selected job records and stops any active tasks.
- **Postcondition**: Selected jobs are removed from the system.
- **Related route**: `DELETE /api/jobs/{job_id}` (invoked in bulk from the UI)

---

### 📦 Translation History

## UC-14: View Translation History

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Main flow**:
  1. Scholar navigates to History page.
  2. Frontend calls `GET /api/translations?limit=20&offset=0`.
  3. Backend returns paginated translation list with total count.
- **Postcondition**: Translation history displayed with pagination.
- **Related route**: `GET /api/translations`

## UC-15: View Translation Details

- **Actor**: Scholar
- **Precondition**: Authenticated. Translation exists.
- **Main flow**:
  1. Scholar clicks on a translation in history.
  2. Frontend calls `GET /api/translations/{id}`.
  3. Backend returns full translation record (image, OCR text, corrected text, RAG context, translation, note, models used, prompt).
- **Postcondition**: Full translation details displayed.
- **Related route**: `GET /api/translations/{id}`

## UC-16: Delete Translation

- **Actor**: Scholar
- **Precondition**: Authenticated. Translation exists and belongs to user.
- **Main flow**:
  1. Scholar clicks "Delete" on a translation.
  2. Frontend calls `DELETE /api/translations/{id}`.
  3. Backend deletes the translation record.
- **Postcondition**: Translation removed from history.
- **Related route**: `DELETE /api/translations/{id}`


## UC-18: Share Translation

- **Actor**: Scholar
- **Precondition**: Authenticated. Translation exists and is not already shared.
- **Main flow**:
  1. Scholar clicks "Share" on a translation.
  2. Frontend calls `POST /api/translations/{id}/share`.
  3. Backend generates a unique share_id (UUID) and sets is_shared=true.
  4. Backend returns the share_id.
  5. Frontend constructs public URL: `/share/{share_id}`.
- **Postcondition**: Translation is publicly accessible via share link.
- **Related route**: `POST /api/translations/{id}/share`

## UC-19: Unshare Translation

- **Actor**: Scholar
- **Precondition**: Authenticated. Translation is currently shared.
- **Main flow**:
  1. Scholar clicks "Unshare" on a shared translation.
  2. Frontend calls `POST /api/translations/{id}/unshare`.
  3. Backend sets is_shared=false and removes share_id.
- **Postcondition**: Translation is no longer publicly accessible.
- **Related route**: `POST /api/translations/{id}/unshare`

## UC-20: View Shared Translation

- **Actor**: Visitor (no auth required)
- **Precondition**: A valid share_id exists and translation is shared.
- **Main flow**:
  1. Visitor opens `/share/{share_id}`.
  2. Frontend calls `GET /api/public/translations/{share_id}`.
  3. Backend returns the translation data (without auth check).
- **Postcondition**: Shared translation displayed to anyone with the link.
- **Related route**: `GET /api/public/translations/{share_id}`

---

### 📦 Settings

## UC-21: Manage Prompts (CRUD)

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Sub-use-cases**:

### UC-21a: List Prompts
  - Frontend calls `GET /api/prompts`.
  - Backend returns all prompts for the user.
  - **Related route**: `GET /api/prompts`

### UC-21b: View Prompt
  - Frontend calls `GET /api/prompts/{id}`.
  - Backend returns prompt details (title, content).
  - **Related route**: `GET /api/prompts/{id}`

### UC-21c: Create Prompt
  - Scholar fills in title and content on `/prompts/new`.
  - Frontend calls `POST /api/prompts` with `{title, content}`.
  - Backend saves and returns the new prompt.
  - **Related route**: `POST /api/prompts`

### UC-21d: Edit Prompt
  - Scholar edits an existing prompt on `/prompts/{id}/edit`.
  - Frontend calls `PUT /api/prompts/{id}` with updated `{title, content}`.
  - Backend updates and returns the prompt.
  - **Related route**: `PUT /api/prompts/{id}`

### UC-21e: Delete Prompt
  - Scholar clicks delete on a prompt.
  - Frontend calls `DELETE /api/prompts/{id}`.
  - Backend deletes the prompt.
  - **Related route**: `DELETE /api/prompts/{id}`

---

## UC-22: Manage API Keys

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Sub-use-cases**:

### UC-22a: Save API Key
  - Scholar enters an API key for a provider (Gemini or OpenAI) on `/settings/api-keys`.
  - Frontend calls `POST /api/user/api-keys/{provider}` with `{api_key, name, set_active}`.
  - Backend encrypts and stores the key.
  - **Related route**: `POST /api/user/api-keys/{provider}`

### UC-22b: List API Keys
  - Frontend calls `GET /api/user/api-keys/all`.
  - Backend returns all keys with masked values.
  - **Related route**: `GET /api/user/api-keys/all`

### UC-22c: Activate API Key
  - Scholar selects which key to use as active for a provider.
  - Frontend calls `POST /api/user/api-keys/activate` with `{key_id}`.
  - Backend sets the key as active and deactivates others for that provider.
  - **Related route**: `POST /api/user/api-keys/activate`

### UC-22d: Delete API Key (by provider)
  - Frontend calls `DELETE /api/user/api-keys/{provider}`.
  - Backend deletes all keys for that provider.
  - **Related route**: `DELETE /api/user/api-keys/{provider}`

### UC-22e: Delete API Key (by ID)
  - Frontend calls `DELETE /api/user/api-keys/id/{key_id}`.
  - Backend deletes the specific key.
  - **Related route**: `DELETE /api/user/api-keys/id/{key_id}`

---

### 📦 Library

## UC-23: Manage Library (Collections)

- **Actor**: Scholar
- **Precondition**: Authenticated.
- **Sub-use-cases**:

### UC-23a: List Collections
  - Scholar navigates to `/library`.
  - Frontend calls `GET /api/collections`.
  - Backend returns all collections visible to the user (private + global).
  - **Related route**: `GET /api/collections`

### UC-23b: Create Collection
  - Scholar creates a new collection with a name and optional description.
  - Frontend calls `POST /api/collections` with `{name, description}`.
  - Backend creates a private collection with a unique collection_key.
  - **Related route**: `POST /api/collections`

### UC-23c: View Collection Details
  - Scholar navigates to `/library/{id}`.
  - Frontend calls `GET /api/collections/{id}`.
  - Backend returns collection metadata + document list.
  - **Related route**: `GET /api/collections/{id}`

### UC-23d: Update Collection
  - Scholar edits collection name, description, or enabled state.
  - Frontend calls `PATCH /api/collections/{id}` with `{name, description, is_enabled}`.
  - Backend updates the collection. Toggling `is_enabled` controls whether it appears in RAG pipeline.
  - **Related route**: `PATCH /api/collections/{id}`

### UC-23e: Delete Collection
  - Scholar deletes a collection.
  - Frontend calls `DELETE /api/collections/{id}`.
  - Backend deletes the collection, its documents, and the corresponding LanceDB table.
  - **Related route**: `DELETE /api/collections/{id}`

---

## UC-24: Manage Documents (within a Collection)

- **Actor**: Scholar
- **Precondition**: Authenticated. Collection exists and belongs to user.
- **Sub-use-cases**:

### UC-24a: Upload Document
  - Scholar uploads a file (PDF, TXT, MD) to a collection.
  - Frontend calls `POST /api/collections/{id}/documents` with file.
  - Backend saves the file, creates a CollectionDocument record (status=pending).
  - Background task: extract text, chunk, embed via Modal, store vectors in LanceDB.
  - Document status transitions: pending -> processing -> complete (or failed).
  - **Related route**: `POST /api/collections/{id}/documents`

### UC-24b: List Documents
  - Frontend calls `GET /api/collections/{id}/documents`.
  - Backend returns all documents in the collection with their processing status.
  - **Related route**: `GET /api/collections/{id}/documents`

### UC-24c: Delete Document
  - Scholar deletes a document from a collection.
  - Frontend calls `DELETE /api/collections/{id}/documents/{doc_id}`.
  - Backend deletes the document record and removes its vectors from LanceDB.
  - **Related route**: `DELETE /api/collections/{id}/documents/{doc_id}`

---

## UC-25: Search Collections

- **Actor**: Scholar
- **Precondition**: Authenticated. At least one collection with embedded documents.
- **Main flow**:
  1. Scholar enters a search query.
  2. Frontend calls `POST /api/collections/search` with `{query, collection_ids, limit}`.
  3. Backend embeds the query via Modal, searches LanceDB tables, and returns matching chunks.
- **Postcondition**: Search results with source and distance scores displayed.
- **Related route**: `POST /api/collections/search`

---

## Summary Table

| ID | Use Case | Group | Actor | Auth | Relates To |
|----|----------|-------|-------|:---:|------------|
| UC-01 | Authenticate via Google OAuth | Authentication | Visitor | No | --- |
| UC-02 | View Profile | Authentication | Scholar | Yes | --- |
| UC-03 | Log Out | Authentication | Scholar | Yes | --- |
| UC-04 | Translate Manuscript (Single) | Pipeline | Scholar | Yes | includes UC-05..08 |
| UC-05 | Perform OCR | Pipeline | System | --- | included by UC-04 |
| UC-06 | Correct Text | Pipeline | System | --- | included by UC-04 |
| UC-07 | Retrieve Context (RAG) | Pipeline | System | --- | included by UC-04 |
| UC-08 | Generate Translation (LLM) | Pipeline | System | --- | included by UC-04 |
| UC-09 | Get Available Models | Pipeline | Scholar | Yes | --- |
| UC-10 | Run Batch Job | Batch | Scholar | Yes | includes UC-04 |
| UC-11 | View Batch Job Status | Batch | Scholar | Yes | extends UC-10 |
| UC-12 | List Batch Jobs | Batch | Scholar | Yes | --- |
| UC-13 | Delete / Cancel Batch Job | Batch | Scholar | Yes | extends UC-10 |
| UC-14 | View Translation History | History | Scholar | Yes | --- |
| UC-15 | View Translation Details | History | Scholar | Yes | extends UC-14 |
| UC-16 | Delete Translation | History | Scholar | Yes | extends UC-14 |
| UC-18 | Share Translation | History | Scholar | Yes | extends UC-15 |
| UC-19 | Unshare Translation | History | Scholar | Yes | extends UC-18 |
| UC-20 | View Shared Translation | History | Visitor | No | --- |
| UC-21 | Manage Prompts (CRUD) | Settings | Scholar | Yes | --- |
| UC-22 | Manage API Keys | Settings | Scholar | Yes | --- |
| UC-23 | Manage Library (Collections) | Library | Scholar | Yes | --- |
| UC-24 | Manage Documents | Library | Scholar | Yes | extends UC-23 |
| UC-25 | Search Collections | Library | Scholar | Yes | extends UC-23 |
| UC-26 | Filter Jobs by Status | Batch | Scholar | Yes | extends UC-12 |
| UC-27 | Bulk Job Management | Batch | Scholar | Yes | extends UC-12 |
