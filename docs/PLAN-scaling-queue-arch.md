# Project Plan: Scaling Interpres (Queue Architecture)

## 0. Context & Constraints
- **Goal**: Scale app to support multiple concurrent users and batch image processing.
- **Architecture**: Separated API and Worker services using **Redis** for queues and **PostgreSQL** for persistence.
- **Key Requirement**: **Granular Commits** - Each logical step must be committed to demonstrate incremental progress for the thesis.
- **Hardware Agnostic**: AI inference must auto-detect and use `cuda` (NVIDIA), `mps` (Mac Silicon), or fallback to `cpu`.

---

## 🏗 Phase 1: Infrastructure & Environment
**Goal:** Establish the containerized environment with necessary backing services.

### Task 1.1: Docker Compose Setup
- [x] Create `docker-compose.yml`.
- [x] Define services: `redis` (Queue Broker), `postgres` (Database), `adminer` (DB UI).
- [x] Create `.env.example` with config for DB/Redis connections.
- [x] **Verification**: Run `docker-compose up -d` and connect to Redis/Postgres.
> **USER ACTION**: Commit "chore: add docker-compose infrastructure for redis and postgres"

### Task 1.2: Python Dependencies
- [x] Add `celery`, `redis`, `psycopg2-binary` (or `asyncpg`), `sqlalchemy` using `uv`.
- [x] **Verification**: `uv add celery redis psycopg2-binary sqlalchemy` succeeds.
> **USER ACTION**: Commit "build: add dependencies for celery and postgres via uv"

---

## ⚙️ Phase 2: Device Management (GPU/CPU)
**Goal:** Ensure the app runs efficiently on the user's specific hardware before adding complexity.

### Task 2.1: Device Strategy Module
- [x] Create `src/backend/device.py`.
- [x] Implement detection logic:
  - Check `torch.cuda.is_available()`
  - Check `torch.backends.mps.is_available()`
  - Fallback to `cpu`.
- [x] Add logging to safely confirm which device is authorized.
- [x] **Verification**: Run a small script printing the active device.
> **USER ACTION**: Commit "feat(core): implement robust device detection (cuda/mps/cpu)"

### Task 2.2: Refactor Models to use Device Strategy
- [x] Update `services/ocr.py` (Paddle/TrOCR) to accept `device` param.
- [x] Update `services/llm.py` (LocalLLM) to accept `device` param (N/A for API/HTTP based services).
- [x] **Verification**: Run current pipeline; confirm in logs that MPS/CUDA is utilized.
> **USER ACTION**: Commit "refactor: update AI services to use dynamic device allocation"

---

## 💾 Phase 3: Database Migration (SQLite → PostgreSQL)
**Goal:** Move to a robust database capable of handling concurrent writes.

### Task 3.1: Database Configuration
- [x] Refactor `src/backend/db.py` to support PostgreSQL connection strings.
- [x] Ensure `models.py` or schema definitions are compatible.
- [x] **Verification**: App starts and connects to Postgres container instead of `interpres.db`.
> **USER ACTION**: Commit "refactor: switch database backend to postgresql"

### Task 3.2: Job Schema
- [x] Create new table `jobs` (or `tasks`) to track batch processing.
- [x] Columns: `id` (UUID), `status` (queued/processing/completed/failed), `created_at`, `result_json`.
- [x] **Verification**: Verify table creation in Adminer.
> **USER ACTION**: Commit "feat: add jobs table schema for async tracking"

---

## 🔄 Phase 4: Async Worker Implementation
**Goal:** Offload heavy processing from the API to background workers.

### Task 4.1: Celery Configuration
- [x] Create `src/backend/worker.py` (Celery app instance).
- [x] Configure to use Redis as broker and backend.
> **USER ACTION**: Commit "feat: setup basic celery worker configuration"

### Task 4.2: Move Pipeline to Task
- [x] Define `process_batch_task` in `src/backend/tasks.py`.
- [x] Move the `pipeline.run` logic into this task.
- [x] Ensure it updates the `Job` status in Postgres.
> **USER ACTION**: Commit "refactor: encapsulate pipeline logic into celery task"

---

## 🚀 Phase 5: API & Frontend Integration
**Goal:** Expose the asynchronous capabilities to the user.

### Task 5.1: Batch Upload Endpoint
- [x] Update `POST /api/process` (or create new `POST /api/batch`).
- [x] Accept `List[UploadFile]`.
- [x] Create `Job` record in DB.
- [x] Trigger Celery task.
- [x] Return `job_id` immediately.
> **USER ACTION**: Commit "feat(api): implement batch upload and async job triggering"

### Task 5.2: Job Status Endpoint
- [x] Create `GET /api/jobs/{id}`.
- [x] Return status (`queued`, `processing`, `completed`) and results if done.
> **USER ACTION**: Commit "feat(api): add job status polling endpoint"

### Task 5.3: Frontend Polling
- [x] Update Next.js API client to handle batch upload.
- [x] Create `useJobPolling` hook.
- [x] Update UI to show progress bar or status indicator.
> **USER ACTION**: Commit "feat(ui): implement polling mechanism for batch jobs"

---

## 📚 Phase 6: Documentation & Cleanup
**Goal:** Ensure documentation reflects the new architecture.

### Task 6.1: Update Architecture Diagrams
- [ ] Update PlantUML/Mermaid diagrams in `docs/` to show API, Worker, Redis, and Postgres interactions.
- [ ] Generate new diagram images.
> **USER ACTION**: Commit "docs: update system architecture diagrams for queue-based design"

---

## 🔄 Phase 7: CI/CD Pipeline
**Goal:** Automate testing and deployment workflows for GitHub.

### Task 7.1: GitHub Actions CI/CD
- [x] Create `.github/workflows/backend.yml`:
  - Lint with `ruff`
  - Run tests with `pytest`
- [x] Create `.github/workflows/frontend.yml`:
  - Lint with `eslint`
  - Build with `next build`
> **USER ACTION**: Commit "ci: add github actions pipelines for frontend and backend"

---

## Phase 10: Scholarly Knowledge Base (RAG Management)
**Goal:** Allow users to manage their own context libraries (Vector DB).

### Task 10.1: Vector DB Architecture Redesign
- [ ] @[/brainstorm] Multi-tenant Vector DB strategy (User-specific vs. Global).
- [ ] Implement schema updates to link `VectorCollection` to `User`.
- [ ] Update `services/rag.py` to support dynamic collection selection.
> **USER ACTION**: Commit "arch: redesign vector database for multi-tenancy"

### Task 10.2: Document Management UI
- [ ] Create `src/frontend/app/library/page.tsx`.
- [ ] Add "Library" link to `Sidebar.tsx`.
- [ ] Implement document upload (PDF/Text) with target collection selection (Global/Private).
- [ ] Build background task to chunk and embed uploaded documents.
> **USER ACTION**: Commit "feat(ui): add side-bar library page for document ingestion"

---

## Phase 11: Prompt Library Initialization
**Goal:** Provide high-quality starter prompts for scholars.

### Task 11.1: Default Prompt Seeding
- [ ] Create a migration or script to populate `prompts` table with standard scholarly templates:
    - Classical Latin Transcription
    - Medieval Legal Document Analysis
    - Paleographic Feature Extraction
- [ ] **Verification**: New users see "Sample Prompts" in their library upon first login.
> **USER ACTION**: Commit "feat(data): seed database with scholarly sample prompts"

---

## Phase 12: PDF Support (Server-Side)
- [ ] **Dependencies**: Install `pdf2image` and ensuring `poppler-utils` is installed on system.
- [ ] **Validation**: Update `POST /jobs/batch` to detect PDF MIME type.
- [ ] **Processing**:
    - [ ] Read PDF file.
    - [ ] Check page count (Free tier limit: 5 pages).
    - [ ] Convert PDF pages to images (in-memory or temp directory).
    - [ ] Create `Job` items for each generated image.
- [ ] **Frontend**: Update `ImageUpload` validation to accept `.pdf`.
> **USER ACTION**: Commit "feat(backend): add server-side PDF support with page limits"

---

## Phase 13: Advanced Batch Context (Merge-then-Process)
- [ ] **Refactor Tasks**: Break down `process_batch_task` into granular Celery tasks (`ocr_page`, `generate_context`, `translate_page`).
- [ ] **Workflow Orchestration**:
    - [ ] Implement Celery `chord`: Run all OCR tasks in parallel.
    - [ ] **Callback**: Trigger `consolidate_context` task once all OCRs complete.
    - [ ] **Final Step**: Trigger parallel translation tasks using the passed-down Global Context.
- [ ] **Context Generation**:
    - [ ] `consolidate_context`: Merge all pure OCR text.
    - [ ] (Optional) Summarize merged text or prepare it for RAG injection.
- [ ] **Translation Update**: Modify LLM prompts to include this "Global Document Context".
> **USER ACTION**: Commit "feat(ai): implement multi-stage context-aware batch processing"

---

## ✅ Verification Checklist
1.  **Environment**: Docker containers up.
2.  **Hardware**: Logs confirm `mps` (on Mac) or `cuda` is active for Worker.
3.  **Flow**:
    - Upload documents to Library; confirm they appear in RAG retrieval.
    - Use a sample prompt to transcribe a manuscript.
    - Confirm batch processing works with PDFs.
