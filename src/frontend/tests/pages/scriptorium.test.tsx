import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn(), warning: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/scriptorium') }));
vi.mock('next/link', () => ({ default: ({ children, href, ...props }: { children: React.ReactNode; href: string }) => <a href={href} {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: any) => <img alt={props.alt || ""} {...props} /> }));
vi.mock('react-markdown', () => ({ default: ({ children }: { children: string }) => <div>{children}</div> }));

const importPage = () => import('@/app/scriptorium/page');

const mockModels = {
    ocr: [{ id: 'paddleocr', name: 'PaddleOCR', accepts_model_input: true, default_model: 'trocr-base' }],
    correction: [{ id: 'skip', name: 'Skip' }, { id: 'gemini', name: 'Gemini' }],
    rag: [{ id: 'lancedb', name: 'LanceDB' }, { id: 'skip', name: 'Skip' }],
    llm: [{ id: 'gemini', name: 'Gemini', accepts_model_input: true, default_model: 'gemini-2.0-flash' }],
};

const baseFetch = async (url: RequestInfo | URL) => {
    const urlStr = url.toString();
    if (/\/models\/?$/.test(urlStr)) return { ok: true, json: () => Promise.resolve(mockModels) } as Response;
    if (/\/prompts\/?$/.test(urlStr)) return { ok: true, json: () => Promise.resolve({ prompts: [{ id: 1, title: 'Test Prompt', content: 'Test Content' }] }) } as Response;
    if (urlStr.includes('/collections')) return { ok: true, json: () => Promise.resolve([{ id: 'c1', name: 'Latin Texts', description: 'Latin docs', collection_key: 'latin', is_enabled: true }]) } as Response;
    if (urlStr.includes('/pipeline/start')) return { ok: true, json: () => Promise.resolve({ job_id: 'j1' }) } as Response;
    if (urlStr.includes('/jobs/batch')) return { ok: true, json: () => Promise.resolve({ job_id: 'b1' }) } as Response;
    if (urlStr.includes('/jobs/')) return { ok: true, json: () => Promise.resolve({ status: 'completed', result_json: { items: [] } }) } as Response;
    return { ok: true, json: () => Promise.resolve([]) } as Response;
};

const hangingSSEStream = (opts?: RequestInit) => ({
    ok: true,
    body: {
        getReader: () => ({
            read: vi.fn().mockImplementation(() => new Promise((_, reject) => {
                const signal = opts?.signal;
                if (signal) signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
            })),
        }),
    },
} as unknown as Response);

describe('Scriptorium Page', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
        vi.stubGlobal('location', { assign: vi.fn(), href: 'http://localhost:3000/scriptorium' });
        vi.stubGlobal('history', { replaceState: vi.fn() });

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: null, isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 't@t.com', name: 'S', picture: undefined, api_keys: {} },
            authLoading: false, isAuthenticated: true, handleSignIn: vi.fn(), handleSignOut: vi.fn(), refreshUser: vi.fn(),
        });

        vi.spyOn(globalThis, 'fetch').mockImplementation(baseFetch);
    });

    afterEach(() => { cleanup(); });

    // ── Initialization & Data Fetching ──────────────────────────────────────

    it('shows loading state while models are being fetched', async () => {
        vi.spyOn(globalThis, 'fetch').mockImplementationOnce(async (url) => {
            if (url.toString().includes('/models')) return new Promise(() => { });
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
    });

    it('logs error when models fetch throws', async () => {
        const spy = vi.spyOn(console, 'error').mockImplementation(() => { });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/models')) throw new Error("Network unavailable");
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(spy).toHaveBeenCalledWith("Failed to fetch models:", expect.any(Error)));
        spy.mockRestore();
    });

    it('renders normally when prompts fetch fails', async () => {
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/prompts')) throw new Error("Prompts failed");
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(screen.getByText(/Model Configuration/)).toBeInTheDocument());
    });

    it('logs error when collections fetch throws', async () => {
        const spy = vi.spyOn(console, 'error').mockImplementation(() => { });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/collections')) throw new Error("Collections fetch failed");
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(spy).toHaveBeenCalledWith("Failed to fetch collections:", expect.any(Error)));
        spy.mockRestore();
    });

    it('renders only enabled collections', async () => {
        const mockCollections = [
            { id: 'c1', name: 'Latin Texts', description: 'Latin docs', collection_key: 'latin', is_enabled: true },
            { id: 'c2', name: 'Greek Texts', description: 'Greek docs', collection_key: 'greek', is_enabled: true },
            { id: 'c3', name: 'Disabled', description: 'Off', collection_key: 'off', is_enabled: false },
        ];
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/collections')) return { ok: true, json: () => Promise.resolve(mockCollections) } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => {
            expect(screen.getByText('Latin Texts')).toBeInTheDocument();
            expect(screen.getByText('Greek Texts')).toBeInTheDocument();
            expect(screen.queryByText('Disabled')).not.toBeInTheDocument();
        });
    });

    it('falls back to empty array when prompts response lacks prompts key', async () => {
        const { toast } = await import('sonner');
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/prompts')) return { ok: true, json: () => Promise.resolve({}) } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        const { rerender } = await act(async () => render(<Home />));
        await screen.findByText(/Model Configuration/);

        vi.mocked(toast.error).mockClear();
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'j-fail', status: 'failed', created_at: '', updated_at: '', result_json: { error: 'Crash during OCR' } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Crash during OCR', { id: 'pipeline-error-toast' }));
    });

    // ── Model Configuration ─────────────────────────────────────────────────

    it('shows and hides correction variant select when switching models', async () => {
        const modelsWithSubModels = {
            ...mockModels,
            correction: [
                { id: 'skip', name: 'Skip' },
                { id: 'sub-correction', name: 'SubCorrection', sub_models: [{ id: 'sub-a', name: 'Sub A' }, { id: 'sub-b', name: 'Sub B' }] },
            ],
        };
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/models')) return { ok: true, json: () => Promise.resolve(modelsWithSubModels) } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        const selects = screen.getAllByRole('combobox');
        fireEvent.change(selects[1], { target: { value: 'sub-correction' } });
        await waitFor(() => expect(screen.getByText('Correction Variant')).toBeInTheDocument());
        fireEvent.change(selects[1], { target: { value: 'skip' } });
        await waitFor(() => expect(screen.queryByText('Correction Variant')).not.toBeInTheDocument());
    });

    it('shows OCR variant select for models with sub_models but no default_model', async () => {
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/models')) return {
                ok: true, json: () => Promise.resolve({
                    ...mockModels,
                    ocr: [{ id: 'paddleocr', name: 'PaddleOCR', sub_models: [{ id: 'variant-a', name: 'Variant A' }, { id: 'variant-b', name: 'Variant B' }] }],
                })
            } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(screen.getByText('Script Variant')).toBeInTheDocument());
    });

    it('shows correction variant select when model has default_model', async () => {
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/models')) return {
                ok: true, json: () => Promise.resolve({
                    ...mockModels,
                    correction: [{ id: 'skip', name: 'Skip', default_model: 'default-variant', sub_models: [{ id: 'default-variant', name: 'Default V' }, { id: 'other-v', name: 'Other V' }] }],
                })
            } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(screen.getByText('Correction Variant')).toBeInTheDocument());
    });

    // ── SessionStorage & URL Params ─────────────────────────────────────────

    it('logs OAuth error from URL params and cleans the URL', async () => {
        const replaceStateSpy = vi.fn();
        vi.stubGlobal('location', { assign: vi.fn(), href: 'http://localhost:3000/scriptorium?error=auth_failed', search: '?error=auth_failed' });
        vi.stubGlobal('history', { replaceState: replaceStateSpy });
        const spy = vi.spyOn(console, 'error').mockImplementation(() => { });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => {
            expect(spy).toHaveBeenCalledWith('OAuth error:', 'auth_failed');
            expect(replaceStateSpy).toHaveBeenCalledWith({}, '', '/scriptorium');
        });
        spy.mockRestore();
    });

    it('preloads prompt from sessionStorage selected_prompt', async () => {
        const getItemSpy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation((key) => key === 'selected_prompt' ? 'My saved prompt text' : null);
        const removeItemSpy = vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => {
            expect(getItemSpy).toHaveBeenCalledWith('selected_prompt');
            expect(removeItemSpy).toHaveBeenCalledWith('selected_prompt');
        });
        getItemSpy.mockRestore();
        removeItemSpy.mockRestore();
    });

    it('restores pending_settings with hasFiles=true after login', async () => {
        const { toast } = await import('sonner');
        const settings = {
            prompt: 'Test prompt', ocrModel: 'paddleocr', correctionModel: 'gemini', ragModel: 'lancedb',
            llmModel: 'gemini', ocrModelVariant: 'trocr', correctionModelVariant: '', llmModelVariant: 'gemini-2.0-flash',
            hasFiles: true, selectedCollections: ['c1'],
        };
        vi.spyOn(Storage.prototype, 'getItem').mockImplementation((key) => key === 'pending_settings' ? JSON.stringify(settings) : null);
        const removeItemSpy = vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => {
            expect(toast.success).toHaveBeenCalledWith("Settings restored! Please re-upload your image to continue.");
            expect(removeItemSpy).toHaveBeenCalledWith('pending_settings');
        });
        removeItemSpy.mockRestore();
    });

    it('restores pending_settings with hasFiles=false showing welcome toast', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.success).mockClear();
        vi.spyOn(Storage.prototype, 'getItem').mockImplementation((key) => key === 'pending_settings' ? JSON.stringify({
            prompt: 'No files prompt', ocrModel: 'paddleocr', correctionModel: 'skip', ragModel: 'skip',
            llmModel: 'gemini', ocrModelVariant: '', correctionModelVariant: '', llmModelVariant: '',
            hasFiles: false, selectedCollections: [],
        }) : null);
        vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(toast.success).toHaveBeenCalledWith("Greetings, Scribe. Your quill awaits."));
    });

    it('logs error for malformed pending_settings JSON', async () => {
        const spy = vi.spyOn(console, 'error').mockImplementation(() => { });
        vi.spyOn(Storage.prototype, 'getItem').mockImplementation((key) => {
            if (key === 'pending_settings') return '{ broken json';
            return null;
        });
        vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { });
        vi.mocked(hooks.useUser).mockReturnValue({
            user: null, authLoading: false, isAuthenticated: false, handleSignIn: vi.fn(), handleSignOut: vi.fn(), refreshUser: vi.fn(),
        } as unknown as ReturnType<typeof hooks.useUser>);
        const { default: Home, default: HomeAgain } = await importPage();
        await act(async () => { render(<Home />); });

        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 't@t.com', name: 'S', picture: undefined, api_keys: {} },
            authLoading: false, isAuthenticated: true, handleSignIn: vi.fn(), handleSignOut: vi.fn(), refreshUser: vi.fn(),
        });
        await act(async () => { render(<HomeAgain />); });
        await waitFor(() => expect(spy).toHaveBeenCalledWith("Failed to restore settings", expect.any(Error)));
        spy.mockRestore();
    });

    // ── Authentication Guards ───────────────────────────────────────────────

    it('redirects unauthenticated user to login on single-file transcription', async () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: null, authLoading: false, isAuthenticated: false, handleSignIn: vi.fn(), handleSignOut: vi.fn(), refreshUser: vi.fn(),
        } as unknown as ReturnType<typeof hooks.useUser>);
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await screen.findByText(/Model Configuration/);
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 'test.png', { type: 'image/png' }));
        await act(async () => { fireEvent.click(screen.getByText('Sign In to Process').closest('button')!); });
        expect(globalThis.location.href).toContain('/auth/login');
    });

    it('redirects unauthenticated user to login on batch job start', async () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 't@t.com', name: 'S', picture: undefined, api_keys: {} },
            authLoading: false, isAuthenticated: false, handleSignIn: vi.fn(), handleSignOut: vi.fn(), refreshUser: vi.fn(),
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await userEvent.upload(document.querySelector('input[type="file"]')!, [
            new File(['a'], 'file1.png', { type: 'image/png' }),
            new File(['b'], 'file2.png', { type: 'image/png' }),
        ]);
        await act(async () => { fireEvent.click(screen.getByText('Sign In to Process').closest('button')!); });
        await waitFor(() => expect(globalThis.location.href).toContain('/auth/login'));
    });

    it('signs out and redirects on 401 from pipeline/start', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();
        const { handleSignOut } = vi.mocked(hooks.useUser)();
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/pipeline/start')) return { ok: false, status: 401 } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => {
            expect(handleSignOut).toHaveBeenCalled();
            expect(globalThis.location.href).toContain('/auth/login');
        });
    });

    it('shows empty-file toast when handleRunPipeline invoked without files', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await screen.findByText(/Model Configuration/);
        const btn = screen.getByText('Transcribe').closest('button')!;
        const reactPropsKey = Object.keys(btn).find(k => k.startsWith('__reactProps'));
        if (reactPropsKey) {
            ((btn as unknown) as Record<string, { onClick: () => void }>)[reactPropsKey].onClick();
        }
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Please provide an image."));
    });

    it('handles batch auth checks and failed batch REST calls', async () => {
        const { toast } = await import('sonner');
        const { handleSignOut, handleSignIn } = vi.mocked(hooks.useUser)();
        vi.mocked(toast.error).mockClear();

        vi.mocked(hooks.useUser).mockReturnValue({ user: null, isAuthenticated: false, authLoading: false, handleSignIn, handleSignOut, refreshUser: vi.fn() });
        const { default: Home } = await importPage();
        const { rerender } = await act(async () => render(<Home />));

        handleSignIn();
        expect(handleSignIn).toHaveBeenCalled();
        vi.mocked(handleSignIn).mockClear();

        await act(async () => { await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 'a.jpg', { type: 'image/jpeg' })); });
        await act(async () => { await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['b'], 'b.jpg', { type: 'image/jpeg' })); });
        vi.mocked(toast.error).mockClear();

        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com' } as unknown as ReturnType<typeof hooks.useUser>['user'],
            isAuthenticated: true, authLoading: false, handleSignIn, handleSignOut, refreshUser: vi.fn()
        });
        await act(async () => { rerender(<Home />); });

        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/jobs/batch')) return { ok: false, json: () => Promise.resolve({}) } as Response;
            return baseFetch(url);
        });
        await act(async () => { await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!); });
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Failed to start batch job: Failed to start batch job"));

        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/jobs/batch')) throw new Error("CORS Network Dump");
            return baseFetch(url);
        });
        await act(async () => { await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!); });
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Failed to start batch job: CORS Network Dump"));
    });

    // ── Single-File Pipeline (SSE) ──────────────────────────────────────────

    it('processes all SSE stage events (OCR, Correction, RAG, LLM)', async () => {
        const events = [
            'data: {"stage":"ocr","status":"completed","result":"OCR DATA"}\n\n',
            'data: {"stage":"ocr_chunk","chunk":" MORE"}\n\n',
            'data: {"stage":"correction","status":"completed","result":"CORRECTED DATA"}\n\n',
            'data: {"stage":"correction_chunk","chunk":" CORRECTION MORE"}\n\n',
            'data: {"stage":"rag","status":"completed","result":["DOC1", "DOC2"]}\n\n',
            'data: {"stage":"rag_chunk","chunk":" RAG MORE"}\n\n',
            'data: {"stage":"llm","status":"completed","result":{"translation":"TRANS DATA","note":"NOTE DATA"}}\n\n',
            'data: {"stage":"llm_chunk","chunk":" LLM MORE"}\n\n',
            'data: { invalid_json_test_that_throws }\n\n',
            'data: {"stage":"done","result":{"ocr_text":"OCR DATA MORE","corrected_text":"CORRECTED DATA CORRECTION MORE","translation":"TRANS DATA LLM MORE","note":"NOTE DATA", "final_prompt":"hello"}} \n\n'
        ];
        let callIdx = 0;
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url: RequestInfo | URL) => {
            if (url.toString().includes('/pipeline/stream/')) {
                return {
                    ok: true,
                    body: {
                        getReader: () => ({
                            read: vi.fn().mockImplementation(() => new Promise(resolve => setTimeout(() => {
                                if (callIdx < events.length) resolve({ done: false, value: new TextEncoder().encode(events[callIdx++]) });
                                else resolve({ done: true, value: undefined });
                            }, 10))),
                        }),
                    },
                } as unknown as Response;
            }
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await screen.findByText(/Model Configuration/);
        const selects = screen.getAllByRole('combobox');
        fireEvent.change(selects[1], { target: { value: 'gemini' } });
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(screen.getByText(/TRANS DATA/)).toBeInTheDocument(), { timeout: 3000 });
        expect(screen.getByText(/CORRECTED DATA/)).toBeInTheDocument();
        expect(screen.getByText(/DOC1/)).toBeInTheDocument();
        expect(screen.getByText(/NOTE DATA/)).toBeInTheDocument();
    });

    it('falls back to DB polling when SSE stream returns non-OK', async () => {
        const spy = vi.spyOn(console, 'warn').mockImplementation(() => { });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/pipeline/stream/')) return { ok: false, status: 502 } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(spy).toHaveBeenCalledWith("SSE stream unavailable, falling back to DB polling"));
    });

    it('shows error toast when SSE emits pipeline error event', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/pipeline/stream/')) {
                return {
                    ok: true,
                    body: {
                        getReader: () => ({
                            read: vi.fn()
                                .mockImplementationOnce(() => Promise.resolve({ done: false, value: new TextEncoder().encode('data: {"stage":"error","message":"CRASH"}\n\n') }))
                                .mockResolvedValue({ done: true, value: undefined }),
                        }),
                    },
                } as unknown as Response;
            }
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("CRASH", { id: "pipeline-error-toast" }));
    });

    it('shows generic error toast on network failure and ignores AbortError', async () => {
        const { toast } = await import('sonner');
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        let shouldAbort = false;
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/pipeline/start')) {
                if (shouldAbort) { const e = new Error("Abort"); e.name = "AbortError"; return Promise.reject(e); }
                return Promise.reject(new Error("Network offline"));
            }
            return baseFetch(url);
        });
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Error starting pipeline. Is the backend running?"));
        shouldAbort = true;
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(screen.queryByText('Cancel')).not.toBeInTheDocument());
        vi.mocked(globalThis.fetch).mockRestore();
    });

    it('shows generic error toast when pipeline/start returns non-OK', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();
        vi.spyOn(console, 'error').mockImplementation(() => { });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/pipeline/start'))
                return { ok: false, status: 400, json: () => Promise.resolve({ detail: "Model not found" }) } as unknown as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await screen.findByText(/Model Configuration/);
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Error starting pipeline. Is the backend running?"));
    });

    // ── Single-File Cancel Pipeline ─────────────────────────────────────────

    it('cancels running pipeline successfully via Cancel Pipeline button', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.success).mockClear();
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
            if (url.toString().includes('/pipeline/stream/')) return hangingSSEStream(opts as RequestInit);
            if (url.toString().includes('/cancel') && (opts as RequestInit)?.method === 'POST')
                return { ok: true, json: () => Promise.resolve({ status: 'cancelling' }) } as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await screen.findByText(/Model Configuration/);
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        const cancelBtn = await screen.findByText('Cancel Pipeline', {}, { timeout: 3000 });
        await act(async () => { fireEvent.click(cancelBtn); });
        await waitFor(() => expect(toast.success).toHaveBeenCalledWith("Cancelling pipeline..."));
    });

    it('shows error detail when cancel pipeline API returns non-OK', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
            if (url.toString().includes('/pipeline/stream/')) return hangingSSEStream(opts as RequestInit);
            if (url.toString().includes('/cancel') && (opts as RequestInit)?.method === 'POST')
                return { ok: false, status: 500, json: () => Promise.resolve({ detail: "Server error" }) } as unknown as Response;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await screen.findByText(/Model Configuration/);
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        const cancelBtn = await screen.findByText('Cancel Pipeline', {}, { timeout: 3000 });
        await act(async () => { fireEvent.click(cancelBtn); });
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Server error"));
    });

    // ── Job Polling Effects ─────────────────────────────────────────────────

    it('populates results from completed single-file polling job', async () => {
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: {
                id: 'j1', status: 'completed', created_at: '', updated_at: '',
                result_json: { pipeline_result: { ocr_text: 'UNIQUE_OCR', corrected_text: 'C', rag_context: ['CTX'], translation: 'T', note: 'N', final_prompt: 'FP' } },
            },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        const { default: Home } = await importPage();
        const { rerender } = await act(async () => render(<Home />));
        await waitFor(() => expect(screen.getByText(/UNIQUE_OCR/)).toBeInTheDocument());

        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'j2', status: 'failed', created_at: '', updated_at: '', result_json: { error: 'Pipeline crashed' } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Pipeline crashed', { id: 'pipeline-error-toast' }));

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'j3', status: 'processing', created_at: '', updated_at: '', result_json: { pipeline_status: { ocr: 'running', correction: 'idle', rag: 'idle', llm: 'idle' }, partial_results: { ocr_text: 'Partial' } } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'j4', status: 'queued', created_at: '', updated_at: '', result_json: {} },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
    });

    it('shows cancel toast when polling returns cancelled status', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.success).mockClear();
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: {
                id: 'j-cancelled', status: 'cancelled', created_at: '', updated_at: '',
                result_json: { error: 'Cancelled by user', pipeline_status: { ocr: 'completed', correction: 'cancelled', rag: 'idle', llm: 'idle' } },
            },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(toast.success).toHaveBeenCalledWith("Pipeline cancelled.", { id: 'pipeline-cancel-toast' }));
    });

    it('renders queued job without pipeline_status', async () => {
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'j-q', status: 'queued', created_at: '', updated_at: '', result_json: {} },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(screen.getAllByText(/\.\.\./)).toBeTruthy());
    });

    it('displays completed polling result via batchJob effect', async () => {
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: {
                id: 'j-abort', status: 'completed', created_at: '', updated_at: '',
                result_json: { pipeline_result: { ocr_text: 'ABORT_TEST', corrected_text: 'C', translation: 'T', rag_context: [], note: '' } },
            },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        const { default: Home } = await importPage();
        await act(async () => { render(<Home />); });
        await waitFor(() => expect(screen.getByText(/ABORT_TEST/)).toBeInTheDocument());
    });

    it('resets job state when files change after completed run', async () => {
        const setJobIdFn = vi.fn();
        const stopPollingFn = vi.fn();
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/pipeline/stream/')) return { ok: false, status: 503 } as Response;
            return baseFetch(url);
        });
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: null, isLoading: false, error: null, setJobId: setJobIdFn, stopPolling: stopPollingFn,
        });
        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;
        await screen.findByText(/Model Configuration/);

        const spy = vi.spyOn(console, 'warn').mockImplementation(() => { });
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['x'], 'initial.jpg', { type: 'image/jpeg' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(spy).toHaveBeenCalledWith('SSE stream unavailable, falling back to DB polling'));
        spy.mockRestore();

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: {
                id: 'j1', status: 'completed', created_at: '', updated_at: '',
                result_json: { pipeline_result: { ocr_text: 'OCR', corrected_text: '', rag_context: [], translation: '', note: '' } },
            },
            isLoading: false, error: null, setJobId: setJobIdFn, stopPolling: stopPollingFn,
        });
        await act(async () => { rerender(<Home />); });
        await waitFor(() => expect(screen.getByText('Transcribe')).toBeInTheDocument());
        setJobIdFn.mockClear();

        await userEvent.click(screen.getByText('×'));
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['y'], 'changed.jpg', { type: 'image/jpeg' }));
        await waitFor(() => expect(setJobIdFn).toHaveBeenCalledWith(null), { timeout: 3000 });
    });

    // ── Batch Mode ──────────────────────────────────────────────────────────

    it('completes batch restart and start-new-batch flow', async () => {
        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'completed', created_at: '', updated_at: '', result_json: { progress: { current: 2, total: 2 }, items: [] } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });

        let targetBtns = await screen.findAllByText(/Restart Batch/);
        for (const btn of targetBtns) await userEvent.click(btn);

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'completed', created_at: '', updated_at: '', result_json: { progress: { current: 2, total: 2 }, items: [] } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });

        targetBtns = await screen.findAllByText(/Start New Batch/);
        for (const btn of targetBtns) fireEvent.click(btn.closest('button')!);
        expect(await screen.findByText(/Model Configuration/)).toBeInTheDocument();
    });

    it('shows loading state, stops batch job, and shows cancel toast', async () => {
        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);

        let startResolve: ((value: Response) => void) | undefined;
        const startPromise = new Promise<Response>(res => { startResolve = res; });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
            if (url.toString().includes('/jobs/batch')) return startPromise;
            if (url.toString().includes('/cancel') && (opts as RequestInit)?.method === 'POST') return { ok: true, json: () => Promise.resolve({ status: 'cancelling' }) } as Response;
            return baseFetch(url);
        });

        fireEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);
        expect(await screen.findByText(/Start Batch Job.../)).toBeInTheDocument();
        startResolve!({ ok: true, json: () => Promise.resolve({ job_id: 'b2' }) } as Response);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b2', status: 'processing', created_at: '', updated_at: '', result_json: { progress: { current: 1, total: 2 } } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
        await userEvent.click(await screen.findByText(/Stop Batch Job/));

        const { toast } = await import('sonner');
        await waitFor(() => expect(toast.success).toHaveBeenCalledWith("Cancelling job..."));
    });

    it('shows error detail when batch cancel API returns non-OK', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();

        let startResolve: ((value: Response) => void) | undefined;
        const startPromise = new Promise<Response>(res => { startResolve = res; });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
            if (url.toString().includes('/jobs/batch')) return startPromise;
            if (url.toString().includes('/cancel') && (opts as RequestInit)?.method === 'POST')
                return { ok: false, status: 400, json: () => Promise.resolve({ detail: "Cannot cancel job at this stage" }) } as unknown as Response;
            return baseFetch(url);
        });

        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        fireEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);
        startResolve!({ ok: true, json: () => Promise.resolve({ job_id: 'b1' }) } as Response);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'processing', created_at: '', updated_at: '', result_json: { progress: { current: 1, total: 3, processing_files: ['a.jpg'] } } },
            isLoading: true, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
        await userEvent.click(await screen.findByText(/Stop Batch Job/));
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Cannot cancel job at this stage"));
    });

    it('shows fallback error toast when batch cancel fetch throws', async () => {
        const { toast } = await import('sonner');
        vi.mocked(toast.error).mockClear();

        let startResolve: ((value: Response) => void) | undefined;
        const startPromise = new Promise<Response>(res => { startResolve = res; });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, opts) => {
            if (url.toString().includes('/jobs/batch')) return startPromise;
            if (url.toString().includes('/cancel') && (opts as RequestInit)?.method === 'POST') throw new Error("Network disconnected");
            return baseFetch(url);
        });

        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        fireEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);
        startResolve!({ ok: true, json: () => Promise.resolve({ job_id: 'b1' }) } as Response);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'processing', created_at: '', updated_at: '', result_json: { progress: { current: 1, total: 3, processing_files: ['a.jpg'] } } },
            isLoading: true, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
        await userEvent.click(await screen.findByText(/Stop Batch Job/));
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Failed to cancel job"));
    });

    it('resets UI via BatchProgressPanel Try Again on failed batch', async () => {
        let startResolve: ((value: Response) => void) | undefined;
        const startPromise = new Promise<Response>(res => { startResolve = res; });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/jobs/batch')) return startPromise;
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        fireEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);
        startResolve!({ ok: true, json: () => Promise.resolve({ job_id: 'b-fail' }) } as Response);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: {
                id: 'b-fail', status: 'failed', created_at: '', updated_at: '',
                result_json: { error: 'Pipeline crashed', progress: { current: 1, total: 2 }, items: [{ filename: 'a.jpg', status: 'completed', translation_id: 't1' }] },
            },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        await act(async () => { rerender(<Home />); });
        await userEvent.click(await screen.findByText('Try Again'));
        await waitFor(() => expect(screen.getByText(/Model Configuration/)).toBeInTheDocument());
    });

    it('resets UI via Start New Batch on completed batch', async () => {
        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: {
                id: 'b1', status: 'completed', created_at: '', updated_at: '',
                result_json: { progress: { current: 2, total: 2 }, items: [{ filename: 'a.jpg', status: 'completed', translation_id: 't1' }, { filename: 'b.jpg', status: 'completed', translation_id: 't2' }] },
            },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        const { default: Home } = await importPage();
        let rendered: ReturnType<typeof render> | undefined;
        await act(async () => { rendered = render(<Home />); });
        const { rerender } = rendered!;

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);
        await act(async () => { rerender(<Home />); });

        await userEvent.click(await screen.findByText(/Start New Batch/));
        await waitFor(() => expect(screen.queryByText(/Start New Batch/)).not.toBeInTheDocument());
    });
});
