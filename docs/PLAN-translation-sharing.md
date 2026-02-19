# Plan: Translation Sharing

## Overview
This feature allows scholars to generate a universally accessible, unguessable sharing link (`yourapp.com/share/[uuid]`) for a completed translation in their archives. Unauthenticated users visiting this link will see the side-by-side view of the original manuscript and the translated text, identical to the scholar's view. Scholars can toggle sharing on and off; turning sharing off will immediately invalidate the link.

## Project Type
WEB (Includes API Backend + Frontend UI)

## Success Criteria
1. Scholars can toggle a "Share Publicly" switch on any translation in their Archives.
2. An unguessable, unique URL is generated upon sharing.
3. Unauthenticated users can visit the URL and view the original image and translated text side-by-side.
4. If the scholar turns off sharing, the public URL returns a 404/Not Found.

## Tech Stack
- **Database (PostgreSQL):** Update existing translation/job table to include sharing state and ID.
- **Backend (FastAPI):** New public endpoints for retrieving shared translation data.
- **Frontend (Next.js):**
    - Archive Action: Toggle switch and link copy functionality.
    - Public Route: `/share/[share_id]` page reusing the existing side-by-side viewer components but stripped of editing controls.

## File Structure Additions/Modifications
- **Backend:**
    - Models: Add `is_shared` (bool) and `share_id` (UUID) to the Translation/Job model.
    - Router: Add `GET /api/public/translations/{share_id}` (unauthenticated).
    - Service: Add logic to toggle sharing status.
- **Frontend:**
    - Route: Create `app/share/[share_id]/page.tsx` for the public view.
    - Components: Modify the Archive item card to include a share toggle and copy link button.
    - Components: Ensure the side-by-side viewer component is reusable and can render in a read-only mode for the public route.

## Task Breakdown

### Phase 1: Database & Backend Implementation
- [ ] **Task 1: Update Database Schema**
    - **INPUT:** Existing Translation/Job model in `src/backend`.
    - **OUTPUT:** Add `is_shared` (default `False`) and `share_id` (UUID, nullable, unique) columns to the database schema and SQLAlchemy models. Add/run Alembic migration.
    - **VERIFY:** Database accepts and persists the new fields.

- [ ] **Task 2: API Endpoints for Sharing Management**
    - **INPUT:** Backend routers.
    - **OUTPUT:** Add authenticated endpoints `POST /api/translations/{id}/share` (generates/sets `share_id`, sets `is_shared=True`) and `POST /api/translations/{id}/unshare` (sets `is_shared=False`, optionally clears `share_id`).
    - **VERIFY:** Endpoints successfully update the database state. 

- [ ] **Task 3: Public Retrieval Endpoint**
    - **INPUT:** Backend routers.
    - **OUTPUT:** Add unauthenticated endpoint `GET /api/public/translations/{share_id}`. This must fetch the translation data AND the associated image URL if `is_shared=True`. Returns 404 if `is_shared=False` or not found.
    - **VERIFY:** Endpoint returns correct data for valid `share_id` and 404 for invalid/disabled ones without requiring an auth token.

### Phase 2: Frontend Implementation
- [ ] **Task 4: Archive UI Updates**
    - **INPUT:** `src/frontend` Archive view components.
    - **OUTPUT:** Add a "Share Publicly" toggle to each translation item. When toggled ON, call the share API, then display the generated `yourapp.com/share/[share_id]` link with a "Copy" button. When toggled OFF, call the unshare API.
    - **VERIFY:** UI successfully updates backend state and displays the correct link.

- [ ] **Task 5: Public Shared View Page**
    - **INPUT:** Existing side-by-side translation viewer component.
    - **OUTPUT:** Create new Next.js route `app/share/[shareId]/page.tsx`. Fetch data from `GET /api/public/translations/{share_id}`. Render the side-by-side view (Image + Text).
    - **VERIFY:** Page loads successfully without login, displays both image and translation correctly, and hides any edit/delete buttons usually available to the owner.

## Phase X: Verification
- [ ] UI/UX check: Does the public view look clean and lack editing controls?
- [ ] Security check: Can unauthenticated users guess the URL? (UUIDv4 ensures no).
- [ ] Security check: Does disabling the share toggle instantly block access to the public URL?
- [ ] E2E Test: Full flow from toggle -> copy link -> viewing in incognito mode.
