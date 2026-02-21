# Code Optimization Plan — Interpres

> Comprehensive optimization of the backend (FastAPI + SQLAlchemy + Modal) and frontend (Next.js + React) codebases. Focuses on code quality, performance, maintainability, and reducing technical debt.

---

## 1 · Backend Optimizations

### 1.1 · Scriptorium Page Decomposition (Frontend — Highest Impact)

**Problem:** `scriptorium/page.tsx` is **920 lines** — a single monolithic component with 20+ `useState` hooks, 10+ `useEffect` hooks, inline SSE parsing logic, inline UI, and complex conditional rendering.

**Changes:**
- Extract SSE event-parsing logic into a dedicated `useSSEStream` hook livesin `lib/hooks.ts`
- Extract pipeline reset/state management into a `usePipelineState` hook
- Extract the "Model Configuration" card into a `ModelConfigPanel` component
- Extract the batch-job summary section into the existing `BatchProgressPanel` or a new `BatchJobSummary` component
- Extract the results-display section (translation, notes, RAG context, final prompt) into a `ResultsPanel` component

---

### 1.2 · Backend Route Duplication — Shared Pipeline Config Extraction

**Problem:** Both `routes/pipeline.py` and `routes/jobs.py` duplicate the same FormData parsing and `Pipeline.from_model_ids()` wiring. Each is ~12 fields of `Form(...)` params.

**Changes:**
- Create a shared Pydantic model or dependency (`PipelineConfigDep`) in `routes/dependencies.py` that extracts and validates:
  - `ocr_model`, `correction_model`, `rag_model`, `llm_model`
  - `*_model_variant` fields
  - `collection_names` (JSON string → list)
  - `prompt`
- Use `Depends(PipelineConfigDep)` in both `start_pipeline` and `create_batch_job`

---

### 1.3 · Auth Dependency Consistency

**Problem:** Some routes use `get_current_user_id(request)` with manual 401 checks, while others use `Depends(get_current_user_required)`. This creates inconsistent auth patterns.

**Changes:**
- Standardise all authenticated routes to use `Depends(get_current_user_required)` or `Depends(get_current_user_optional)` consistently
- Remove manual `get_current_user_id(request)` + `if not user_id: raise 401` blocks in:
  - `routes/translations.py` (6 endpoints)
  - `routes/pipeline.py` (`start_pipeline`)
  - `routes/jobs.py` (`list_jobs`, `create_batch_job`, `get_job_status`, `cancel_job`)

---

### 1.4 · `GPTService` — OpenAI Client Reinstatiation

**Problem:** `GPTService.generate()` creates a **new `OpenAI()` client on every call**. This is wasteful as connection pooling and client setup are repeated.

**Changes:**
- Move `OpenAI(api_key=...)` to `__init__`, matching the `GeminiService` pattern which stores `self._client`

---

### 1.5 · DB Layer — `get_session()` Typed Returns

**Problem:** Several DB functions return plain `dict` (from `_format_translation`, etc.), but the return type is `dict[str, Any]`. The `get_user_api_keys_from_db` loops through providers individually instead of batch-querying.

**Changes:**
- `get_user_api_keys_from_db`: Batch query all API keys for the user in a single DB call instead of N individual calls
- Minor: Remove redundant `session.add(t)` in `share_translation` and `unshare_translation` (SQLAlchemy tracks dirty objects automatically)

---

### 1.6 · Event Bus Memory Leak Prevention

**Problem:** `event_bus.py` uses a global `_subscribers` dict. If `cleanup()` is not called after job completion, subscribers accumulate. There's no TTL or automatic cleanup.

**Changes:**
- Add a `MAX_AGE` cleanup mechanism or ensure `cleanup()` is called in a `finally` block in both `process_pipeline_background` and `process_batch_background`
- Add subscriber count logging/metrics

---

### 1.7 · `pipeline.py` Stream Method — Simplify SSE Event Handlers

**Problem:** `Pipeline.stream()` at 200 lines contains repetitive patterns: each stage follows the exact same try/except/yield pattern with minor variations.

**Changes:**
- Extract a private `_run_stage()` async generator method that encapsulates the common pattern:
  1. Yield `{stage: X, status: running}`
  2. Execute the service call
  3. Yield chunks if streaming
  4. Yield `{stage: X, status: completed, result: Y}`
  5. Handle errors → yield `{stage: X, status: error}`

---

## 2 · Frontend Optimizations

### 2.1 · SSE Event Handler — if/else Chain → Map Dispatch

**Problem:** The SSE event handler in `handleRunPipeline` is a 50-line chain of `if/else if` blocks checking `event.stage`.

**Changes:**
- Replace with a handler map: `const stageHandlers: Record<string, (event) => void> = { ... }`
- Each stage handler updates the corresponding state slice
- Reduces cognitive load and makes adding new stages trivial

---

### 2.2 · `any` Types

**Problem:** `collections` state is typed as `any[]`, and several `.then()` callbacks use `any` parameter types.

**Changes:**
- Define a `Collection` interface in `lib/types.ts`
- Type all collection-related state and callbacks

---

### 2.3 · `useUser` Hook — Duplicate Login Handler

**Problem:** The `useUser` hook exports a `handleLogin`, but `scriptorium/page.tsx` defines its own `handleLogin` that saves settings to `sessionStorage` first. This creates confusion about which login handler is being used.

**Changes:**
- Rename the hook's `handleLogin` to `redirectToLogin` for clarity
- Keep the page-level `handleLogin` that adds session persistence logic

---

### 2.4 · Inline Styles → CSS Variables

**Problem:** Extensive inline `style={{...}}` blocks are repeated across `scriptorium/page.tsx` and other pages with the same medieval theme colours (`#c9a227`, `rgba(61, 41, 20, 0.9)`, etc.).

**Changes:**
- Extract repeated values to CSS custom properties in `globals.css` (many already exist as `--gold`, `--parchment-dark`, etc.)
- Replace inline `style` objects with CSS classes or existing CSS variables where possible

---

## 3 · Cross-Cutting Concerns

### 3.1 · Missing Test Suite

**Problem:** The project has **zero tests** (no `tests/` directory, no test files found). This is a significant gap for a BSc thesis project.

> [!IMPORTANT]
> Adding a test suite is a separate, significant effort. This plan **documents the gap** but does not include writing tests in scope. We recommend a follow-up `/plan` specifically for testing.

---

### 3.2 · `datetime.utcnow()` Deprecation

**Problem:** `routes/dependencies.py` uses `datetime.utcnow()` which is [deprecated in Python 3.12+](https://docs.python.org/3.12/whatsnew/3.12.html).

**Changes:**
- Replace with `datetime.now(datetime.UTC)` or `datetime.now(timezone.utc)`

---

## Summary of Files Modified

| Layer | File | Change |
|-------|------|--------|
| **Backend** | `routes/dependencies.py` | Shared pipeline config, datetime fix |
| **Backend** | `routes/pipeline.py` | Use shared config dep, consistent auth |
| **Backend** | `routes/jobs.py` | Use shared config dep, consistent auth |
| **Backend** | `routes/translations.py` | Consistent auth dependency |
| **Backend** | `services/pipeline.py` | Extract `_run_stage()` helper |
| **Backend** | `services/llm_services.py` | GPTService client init |
| **Backend** | `services/event_bus.py` | Cleanup safety |
| **Backend** | `db/api_keys.py` | Batch query optimization |
| **Frontend** | `app/scriptorium/page.tsx` | Decompose, SSE handler map, remove inline styles |
| **Frontend** | `lib/hooks.ts` | New `useSSEStream` hook, rename `handleLogin` |
| **Frontend** | `lib/types.ts` | Add `Collection` interface |
| **Frontend** | `components/ModelConfigPanel.tsx` | [NEW] Extracted component |
| **Frontend** | `components/ResultsPanel.tsx` | [NEW] Extracted component |

---

## Verification Plan

### Automated
> [!WARNING]
> No existing test suite. All verification is manual until tests are added.

### Manual Verification

Since this is a refactoring plan (no new features), verification focuses on **regression testing**:

1. **Backend smoke test:**
   - Start the backend with `docker compose up` or `uv run uvicorn main:app`
   - Verify `GET /models` returns the model registry
   - Verify `GET /auth/me` returns 401 for unauthenticated requests
   - Verify all existing routes respond correctly

2. **Frontend visual regression:**
   - Run `npm run dev` in `src/frontend`
   - Verify the Scriptorium page renders identically
   - Verify model configuration panel works (select models, variants)
   - Verify single-file pipeline execution with SSE streaming
   - Verify batch mode file upload and job polling

3. **Linting:**
   - Backend: `ruff check src/backend/` should pass
   - Frontend: `npx next lint` should pass

> [!TIP]
> I recommend you provide guidance on which optimizations to prioritise. The highest-impact items are **1.1** (page decomposition) and **1.2** (route dedup). We can tackle them in phases.
