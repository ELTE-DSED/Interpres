import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn(), warning: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/scriptorium') }));
vi.mock('next/link', () => ({ default: ({ children, href, ...props }: { children: React.ReactNode; href: string }) => <a href={href} {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: { alt: string; src: string }) => <img {...props} /> }));
vi.mock('react-markdown', () => ({ default: ({ children }: { children: string }) => <div>{children}</div> }));

const importPage = () => import('@/app/scriptorium/page');

const mockModels = {
    ocr: [{ id: 'paddleocr', name: 'PaddleOCR', accepts_model_input: true, default_model: 'trocr-base' }],
    correction: [{ id: 'skip', name: 'Skip' }, { id: 'gemini', name: 'Gemini' }],
    rag: [{ id: 'lancedb', name: 'LanceDB' }, { id: 'skip', name: 'Skip' }],
    llm: [{ id: 'gemini', name: 'Gemini', accepts_model_input: true, default_model: 'gemini-2.0-flash' }],
};

describe('Scriptorium Maximal Coverage', () => {
    const baseFetch = async (url: RequestInfo | URL) => {
        const urlStr = url.toString();
        if (/\/models\/?$/.test(urlStr)) return { ok: true, json: () => Promise.resolve(mockModels) } as Response;
        if (/\/prompts\/?$/.test(urlStr)) return { ok: true, json: () => Promise.resolve({ prompts: [{ id: 1, title: 'Test Prompt', content: 'Test Content' }] }) } as Response;
        if (urlStr.includes('/collections')) return { ok: true, json: () => Promise.resolve([]) } as Response;
        if (urlStr.includes('/pipeline/start')) return { ok: true, json: () => Promise.resolve({ job_id: 'j1' }) } as Response;
        if (urlStr.includes('/jobs/batch')) return { ok: true, json: () => Promise.resolve({ job_id: 'b1' }) } as Response;
        if (urlStr.includes('/jobs/')) return { ok: true, json: () => Promise.resolve({ status: 'completed', result_json: { items: [] } }) } as Response;
        return { ok: true, json: () => Promise.resolve([]) } as Response;
    };

    beforeEach(() => {
        vi.restoreAllMocks();
        vi.stubGlobal('location', { assign: vi.fn(), href: 'http://localhost:3000/scriptorium' });

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: null, isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 't@t.com', name: 'S', picture: undefined, api_keys: {} },
            authLoading: false, isAuthenticated: true, handleLogin: vi.fn(), handleLogout: vi.fn(),
        });

        vi.spyOn(globalThis, 'fetch').mockImplementation(baseFetch);
    });

    it('renders loading models state', async () => {
        vi.spyOn(globalThis, 'fetch').mockImplementationOnce(async (url) => {
            if (url.toString().includes('/models')) return new Promise(() => { });
            return baseFetch(url);
        });
        const { default: Home } = await importPage();
        render(<Home />);
        expect(screen.getByText(/Loading models.../)).toBeInTheDocument();
    });

    it('handles batch UI interaction and restart', async () => {
        const { default: Home } = await importPage();
        const { rerender } = render(<Home />);

        // Initial setup for Restart Batch
        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'completed', result_json: { progress: { current: 2, total: 2 }, items: [] } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        rerender(<Home />);

        let targetBtns = await screen.findAllByText(/Restart Batch/);
        for (const btn of targetBtns) await userEvent.click(btn);

        // Reset and trigger ALL 'Start New Job' buttons
        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'completed', result_json: { progress: { current: 2, total: 2 }, items: [] } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        rerender(<Home />);

        targetBtns = await screen.findAllByText(/Start New Job/);
        for (const btn of targetBtns) fireEvent.click(btn.closest('button')!);

        expect(await screen.findByText(/Model Configuration/)).toBeInTheDocument();
    });

    it('handles pending UI states, processing tags, and batch cancellation', async () => {
        const { default: Home } = await importPage();
        const { rerender } = render(<Home />);

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);

        let startResolve: any;
        const startPromise = new Promise(res => { startResolve = res; });
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            const urlStr = url.toString();
            if (urlStr.includes('/jobs/batch')) return startPromise as any;
            if (urlStr.includes('/jobs/')) return { ok: true, json: () => Promise.resolve({ detail: "Cancelled" }) } as Response;
            return baseFetch(url);
        });

        const startBtn = screen.getByText(/Start Batch Job/);
        fireEvent.click(startBtn.closest('button')!);

        // Assert "Start Batch Job..." is shown when loading === true during multiple files processing
        expect(await screen.findByText(/Start Batch Job.../)).toBeInTheDocument();

        startResolve!({ ok: true, json: () => Promise.resolve({ job_id: 'b2' }) });

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b2', status: 'processing', result_json: { progress: { current: 1, total: 2 } } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        rerender(<Home />);

        const stopBtn = await screen.findByText(/Stop Batch Job/);
        await userEvent.click(stopBtn);

        const { toast } = await import('sonner');
        expect(toast.warning).toHaveBeenCalledWith(expect.stringContaining("Cancellation requested"));

        // Fail branch tests
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/jobs/')) return { ok: false, json: () => Promise.resolve({ detail: "Server fail" }) } as Response;
            return baseFetch(url);
        });
        await userEvent.click(stopBtn);
        expect(toast.error).toHaveBeenCalledWith("Server fail");

        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (url.toString().includes('/jobs/')) throw new Error("Network drop");
            return baseFetch(url);
        });
        await userEvent.click(stopBtn);
        expect(toast.error).toHaveBeenCalledWith("Failed to cancel job");
    });

    it('handles batch job status "cancelling"', async () => {
        const { default: Home } = await importPage();
        const { rerender } = render(<Home />);

        await userEvent.upload(document.querySelector('input[type="file"]')!, [new File(['a'], 'a.jpg', { type: 'image/jpeg' }), new File(['b'], 'b.jpg', { type: 'image/jpeg' })]);
        await userEvent.click(screen.getByText(/Start Batch Job/).closest('button')!);

        vi.mocked(hooks.useJobPolling).mockReturnValue({
            job: { id: 'b1', status: 'cancelling', result_json: { progress: { current: 1, total: 2 } } },
            isLoading: false, error: null, setJobId: vi.fn(), stopPolling: vi.fn(),
        });
        rerender(<Home />);

        expect(await screen.findByText("Cancelling...")).toBeInTheDocument();
    });

    it('handles SSE stage results (OCR, Correction, RAG, LLM)', async () => {
        const events = [
            'data: {"stage":"ocr","status":"completed","result":"OCR DATA"}\n\n',
            'data: {"stage":"ocr_chunk","chunk":" MORE"}\n\n',
            'data: {"stage":"correction","status":"completed","result":"CORRECTED DATA"}\n\n',
            'data: {"stage":"rag","status":"completed","result":["DOC1", "DOC2"]}\n\n',
            'data: {"stage":"llm","status":"completed","result":{"translation":"TRANS DATA","note":"NOTE DATA"}}\n\n',
            'data: {"stage":"done","result":{"ocr_text":"OCR DATA MORE","corrected_text":"CORRECTED DATA","translation":"TRANS DATA","note":"NOTE DATA"}} \n\n'
        ];
        let callIdx = 0;
        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url: RequestInfo | URL) => {
            if (url.toString().includes('/pipeline/stream/')) {
                return {
                    ok: true,
                    body: {
                        getReader: () => ({
                            read: vi.fn().mockImplementation(() => {
                                return new Promise(resolve => setTimeout(() => {
                                    if (callIdx < events.length) resolve({ done: false, value: new TextEncoder().encode(events[callIdx++]) });
                                    else resolve({ done: true, value: undefined });
                                }, 10)); // Provide tiny delay allowing React to render states
                            }),
                        }),
                    },
                } as any;
            }
            return baseFetch(url);
        });

        const { default: Home } = await importPage();
        render(<Home />);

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

    it('handles SSE pipeline errors and auth errors', async () => {
        const { toast } = await import('sonner');
        const { handleLogout } = vi.mocked(hooks.useUser)();

        let shouldFailAuth = true;

        vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
            if (shouldFailAuth && url.toString().includes('/pipeline/start')) return { ok: false, status: 401 } as Response;

            if (!shouldFailAuth && url.toString().includes('/pipeline/stream/')) {
                return {
                    ok: true,
                    body: {
                        getReader: () => ({
                            read: vi.fn()
                                .mockResolvedValueOnce({ done: false, value: new TextEncoder().encode('data: {"stage":"error","message":"CRASH"}\n\n') })
                                .mockResolvedValue({ done: true, value: undefined }),
                        }),
                    },
                } as any;
            }

            return baseFetch(url);
        });

        const { default: Home } = await importPage();
        render(<Home />);
        await userEvent.upload(document.querySelector('input[type="file"]')!, new File(['a'], 't.png', { type: 'image/png' }));
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);

        await waitFor(() => {
            expect(handleLogout).toHaveBeenCalled();
            expect(globalThis.location.href).toContain('/auth/login');
        });

        shouldFailAuth = false;
        await userEvent.click(screen.getByText('Transcribe').closest('button')!);
        await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Pipeline failed. Please try again."));
    });
});
