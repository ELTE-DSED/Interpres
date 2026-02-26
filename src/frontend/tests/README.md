# Frontend Testing Architecture

This directory contains the comprehensive test suite for the Interpres frontend application. The testing architecture is built on **Vitest**, **React Testing Library (RTL)**, and **jsdom**, designed to achieve high reliability and **>90% code coverage** across all pages, components, and custom hooks.

## Tooling & Execution

The test suite uses **v8** for coverage reporting and **jsdom** to simulate a browser environment in Node.js.

To run the full test suite with coverage:
```bash
npm run test:coverage
```

To run tests in watch mode:
```bash
npx vitest
```

## Core Concepts & Patterns

### 1. React 18 `act()` & Asynchronous Rendering
Since Interpres uses React 18, all state updates—especially those triggered by `fetch` or `setTimeout`—must be wrapped in `act()`. Our tests automate this through:
- **Global Config**: `IS_REACT_ACT_ENVIRONMENT` is set to `true` in `vitest.config.ts`.
- **Manual Wrapping**: Renders and re-renders that trigger effects are wrapped:
  ```typescript
  await act(async () => {
    rendered = render(<MyComponent />);
  });
  ```

### 2. User Interactions
We use `@testing-library/user-event` for realistic event simulation (typing, clicking, file uploads), which provides better coverage of React transitions and validation than `fireEvent`.

### 3. Comprehensive Mocking
- **Hooks**: Core hooks like `useUser` and `useJobPolling` are mocked via `vi.mock('@/lib/hooks')` to isolate UI logic from authentication and polling side-effects.
- **Global Services**: `fetch`, `localStorage`, `sessionStorage`, and `location` are stubbed or spied on to verify API calls and state persistence.
- **Next.js**: `next/navigation` (router/pathname) and `next/link` are globally mocked in `setup.ts`.

---

## Directory Structure

```
src/frontend/tests/
├── components/      # Unit tests for reusable UI elements
├── hooks/           # Business logic isolation (Auth, Polling)
├── pages/           # High-level integration tests (routing, SSE, complex state)
└── setup.ts         # Global test configuration and mocks
```

---

## Page Integration Tests (`tests/pages/`)

### 1. Scriptorium (`scriptorium.test.tsx`)
This is the most complex test suite, covering the primary manuscript analysis pipeline.
*   **Pipeline Execution**: Tests SSE (Server-Sent Events) streaming, mapping stage results (OCR → Correction → RAG → LLM).
*   **Batch Mode**: Simulates multi-file uploads, batch job initiation, and background polling.
*   **Error Support**: Covers auth failures (401), network drops, SSE disconnect fallbacks, and "invalid JSON" SSE payloads.
*   **Persistance**: Verifies `sessionStorage` restoration for `pending_settings` and `selected_prompt`.

### 2. Jobs Dashboard (`jobs.test.tsx`)
*   **Polling Logic**: Verifies that the dashboard correctly initiates/stops polling based on active job counts.
*   **Pipeline Visualization**: Checks status badge coloring and pipeline progress rendering for complex job results.
*   **Batch Interactions**: Tests the ability to expand batch jobs and view nested item results.

### 3. History Page (`history.test.tsx`)
*   **Data Lifecycle**: Tests paginated data fetching, navigation, and empty states.
*   **Social Actions**: Verifies the "Share" toggle logic, link copying (clipboard API), and manuscript deletion flows.
*   **Error Toasts**: Asserts that `sonner` toasts are triggered on API failures.

### 4. Library Page (`library.test.tsx`)
*   **Collection Management**: Tests creating new collections through modals and toggling visibility/share status.
*   **Navigation**: Ensures clicking manuscripts correctly navigates to their specific analysis view.

### 5. API Keys (`api-keys.test.tsx`)
*   **Secret Management**: Tests the creation of new keys, masking of existing keys, and deletion of revoked credentials.
*   **Validation**: Verifies form input constraints and error feedback for duplicate or blank keys.

### 6. Prompts Gallery (`prompts.test.tsx`)
*   **Gallery Rendering**: Checks grid layout of saved prompts and verifies that clicking a prompt allows for editing or deletion.

---

## Component Unit Tests (`tests/components/`)

*   **BatchProgressPanel**: Tests the progress bar, "Process New Batch" reset logic, and viewing specific items in a batch.
*   **ImageUpload**: Massive test suite covering drag-and-drop, URL-to-blob fetching, file removal, and image preview logic.
*   **ModelConfigPanel**: Verifies the dynamic rendering of model variants (e.g., showing sub-models only when a specific provider is selected).
*   **PromptInput**: Tests the saved-prompt dropdown, the "Save Prompt" modal, and auto-filling the textarea.
*   **TranslationModal**: Checks Markdown rendering, image thumbnail displays, and keyboard navigation (ESC to close).
*   **ManuscriptCard**: Verifies model badge colors, date formatting, and mouse hover states.
*   **PipelineStage**: Tests the animated "..." dots for running stages and the "Copy to Clipboard" functionality.
*   **Sidebar**: Verifies all navigation links, brand logo, and active route highlighting.
*   **UserMenu**: Tests authenticated vs unauthenticated states, dropdown menus, and account switching.
*   **FormControls**: Unit tests for custom select dropdowns and input variants.

---

## Hook Logic Tests (`tests/hooks/`)

*   **useUser**: Verifies authentication state transitions between `/auth/me` success and 401 failure, ensuring it handles network drops gracefully.
*   **useJobPolling**: Tests the `setInterval` logic, ensuring it stops polling exactly when a job hits `completed` or `failed` status.

---

## Core Fixtures (`setup.ts`)

Included in the global setup:
- **`sonner`**: Mocks for `toast.success/error`.
- **`next/navigation`**: Returns mock `usePathname()` and `useRouter()`.
- **`next/image`**: Replaces Next.js images with standard `<img>` tags for jsdom compatibility.
- **`react-markdown`**: Simplified to a `div` during tests to avoid heavy parsing overhead.
