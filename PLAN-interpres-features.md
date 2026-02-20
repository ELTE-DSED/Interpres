# PLAN-interpres-features

## Overview
This plan details the implementation for three core features in Interpres:
1. Hard deleting uploaded images from the database.
2. Adding an inline "Save Prompt" prompt input capability in the Scriptorium.
3. Displaying LLM notes underneath the primary translation result but above the context.

## Project Type
WEB (Fullstack: Next.js frontend, Python backend)

## Success Criteria
- Images are permanently (hard) deleted from the database alongside storage deletion when removed via the UI.
- Users can click a text prompt within or near `PromptInput.tsx` to reveal a modal for saving their custom query to the PROMPTS table.
- The `note` returned from the LLM is visibly rendered beneath the translation and above the context block in the existing UI (e.g., `TranslationModal.tsx`).

## Tech Stack
- Frontend: React / Next.js, Tailwind CSS
- Backend: Python FastAPI, SQLAlchemy (PostgreSQL)

## File Structure
- `src/frontend/components/PromptInput.tsx` (Add save text snippet and modal state)
- `src/frontend/components/TranslationModal.tsx` & `BatchProgressPanel.tsx` (Add note rendering)
- `src/frontend/app/actions/imageActions.ts` or API layer (Wire delete API call)
- `src/backend/routes/images.py` (Add/verify DELETE image endpoint)
- `src/backend/db/images.py` (Hard delete DB operation)

## Task Breakdown

### 1. Hard Delete Uploaded Images [Backend] [DONE]
- **Task**: Implement robust hard delete for images.
- **Agent**: `backend-specialist`
- **Priority**: P1
- **Dependencies**: None
- **INPUT→OUTPUT→VERIFY**: `DELETE /images/{id}` → DB hard delete executes → Verify image row is gone from DB.

### 2. Connect Image Deletion [Frontend] [DONE]
- **Task**: Wire UI delete action to backend.
- **Agent**: `frontend-specialist`
- **Priority**: P1
- **Dependencies**: Backend Image Delete Endpoint
- **INPUT→OUTPUT→VERIFY**: User clicks 'X' on image → API call triggered, image removed from state → Verify image disappears from Scriptorium image list.

### 3. Save Prompt Inline Action [Frontend] [DONE]
- **Task**: Add text/button in `PromptInput.tsx` to save prompts.
- **Agent**: `frontend-specialist`
- **Priority**: P2
- **Dependencies**: None
- **INPUT→OUTPUT→VERIFY**: User types prompt, clicks "Save to PROMPTS" → Modal opens, user confirms → Verify `POST /prompts` is called and prompt appears in saved list.

### 4. Display LLM Notes [Frontend & Backend] [DONE]
- **Task**: Display backend `note` field under translation result. Added `note` column to DB, and fixed SSE pipeline.
- **Agent**: `frontend-specialist`
- **Priority**: P2
- **Dependencies**: Backend must already be returning `note` in the translation schema.
- **INPUT→OUTPUT→VERIFY**: Valid translation returned with a note → Note renders beneath translation and above the context → Verify visual layout in UI.

## Phase X: Verification
- [x] Lint: Verify no ESLint/TypeScript errors via `npm run lint`.
- [x] Scripts: Run Python checklist validation (e.g., UI, Security).
- [x] Build: Confirm Next.js `npm run build` succeeds.
- [x] End-to-End: Upload an image, translate with a note, save the prompt, then delete the image. Visual confirm.

