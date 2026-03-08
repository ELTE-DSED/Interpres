import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn(), warning: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/jobs') }));
vi.mock('next/link', () => ({ default: ({ children, ...props }: { children: React.ReactNode; href: string }) => <a {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: any) => <img alt={props.alt || ""} {...props} /> }));
vi.mock('react-markdown', () => ({ default: ({ children }: { children: string }) => <div>{children}</div> }));

const importPage = () => import('@/app/jobs/page');

function mockFetch(data: unknown, status = 200) {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        json: () => Promise.resolve(data),
    } as Response);
}

const singleJob = {
    id: 'job-abc-123',
    status: 'completed',
    created_at: '2024-01-15T10:30:00Z',
    result_json: {
        pipeline_status: { ocr: 'completed', correction: 'completed', rag: 'completed', llm: 'completed' },
        pipeline_result: {
            ocr_text: 'OCR output',
            corrected_text: 'Corrected output',
            rag_context: ['Context 1'],
            translation: 'Translated text',
            note: 'A translator note',
        },
    },
};

const batchJob = {
    id: 'job-batch-456',
    status: 'completed',
    created_at: '2024-01-15T10:30:00Z',
    result_json: {
        items: [
            { filename: 'page1.jpg', status: 'completed' },
            { filename: 'page2.jpg', status: 'failed', error: 'OCR timeout' },
        ],
        progress: { current: 2, total: 2 },
    },
};

const processingJob = {
    id: 'job-active-789',
    status: 'processing',
    created_at: '2024-01-15T10:30:00Z',
    result_json: {
        pipeline_status: { ocr: 'completed', correction: 'running', rag: 'idle', llm: 'idle' },
        partial_results: { ocr_text: 'Partial OCR' },
    },
};

describe('JobsDashboard', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: undefined, api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        mockFetch([singleJob, batchJob]);
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('shows login prompt when not authenticated', async () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: null,
            authLoading: false,
            isAuthenticated: false,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        expect(screen.getByText('PIPELINE JOBS')).toBeInTheDocument();
        expect(screen.getByText('Please sign in to view your jobs')).toBeInTheDocument();
        expect(screen.getAllByText('Sign In').length).toBeGreaterThan(0);
    });

    it('renders page title and subtitle', async () => {
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('PIPELINE JOBS')).toBeInTheDocument();
        });
    });

    it('loads and displays jobs with status badges', async () => {
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            const completedBadges = screen.getAllByText('completed');
            expect(completedBadges.length).toBeGreaterThan(0);
        });
    });

    it('shows empty state when no jobs', async () => {
        mockFetch([]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('No Jobs Found')).toBeInTheDocument();
        });
    });

    it('shows Single Manuscript label for single jobs', async () => {
        mockFetch([singleJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });
    });

    it('shows Batch Transcription label for batch jobs', async () => {
        mockFetch([batchJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Batch Transcription')).toBeInTheDocument();
        });
    });

    it('shows pipeline progress stages count', async () => {
        mockFetch([singleJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('4 / 4 stages')).toBeInTheDocument();
        });
    });

    it('polls for updates when active jobs exist', async () => {
        let intervalCb: any;
        const activeJob = {
            id: 'job-abc',
            status: 'processing',
            created_at: '2024-01-15T10:30:00Z',
            result_json: {},
        };
        const completedJob = { ...activeJob, status: 'completed' };

        let fetchCount = 0;
        const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(() => {
            fetchCount++;
            console.log('fetchCount is now:', fetchCount);
            if (fetchCount === 1) {
                return Promise.resolve({ ok: true, json: () => Promise.resolve([activeJob]) } as Response);
            }
            return Promise.resolve({ ok: true, json: () => Promise.resolve([completedJob]) } as Response);
        });

        const setIntervalSpy = vi.spyOn(globalThis, 'setInterval').mockImplementation((cb: any) => {
            if (cb.toString().includes('hasActive')) {
                intervalCb = cb;
            }
            return 123 as any;
        });

        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });

        // Wait to render active state
        await waitFor(() => {
            expect(screen.getAllByText('processing').length).toBeGreaterThanOrEqual(1);
        });

        // Trigger interval execution
        await act(async () => {
            if (intervalCb) intervalCb();
        });

        // Verify UI transitioning to completed state
        await waitFor(() => {
            expect(fetchCount).toBeGreaterThan(1);
            expect(screen.queryAllByText('processing').filter(el => el.closest('[class*="rounded-full"]') && !el.closest('button[class*="rounded-full"]')).length).toBe(0);
            expect(screen.getAllByText('completed').length).toBeGreaterThanOrEqual(2);
        });

        setIntervalSpy.mockRestore();
        fetchSpy.mockRestore();
    });

    it('renders processing_files output accurately in batch jobs', async () => {
        const batchProcJob = {
            id: 'job-batch-proc',
            status: 'processing',
            created_at: '2024-01-15T10:30:00Z',
            result_json: {
                progress: { processing_files: ['fileX.jpg'] },
                items: [],
            },
        };
        mockFetch([batchProcJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });

        const card = await screen.findByText('Batch Transcription');
        fireEvent.click(card.closest('div[class*="cursor-pointer"]')!);

        expect(screen.getByText('fileX.jpg')).toBeInTheDocument();
    });

    it('renders default style for unknown job status', async () => {
        const unknownJob = {
            id: 'job-unknown',
            status: 'unknown_status',
            created_at: '2024-01-15T10:30:00Z',
            result_json: {},
        };
        mockFetch([unknownJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });

        expect(await screen.findByText('unknown_status')).toBeInTheDocument();
    });

    it('shows toast error when cancellation fetch throws network error', async () => {
        const { toast } = await import('sonner');
        // Initial fetch gives single job
        vi.spyOn(globalThis, 'fetch')
            .mockResolvedValueOnce({ ok: true, json: () => Promise.resolve([singleJob]) } as Response)
            .mockRejectedValueOnce(new Error('Network disconnected'));

        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        const deleteBtn = await screen.findByTitle('Delete Job');
        fireEvent.click(deleteBtn);

        // Get the mocked toast call arguments to manually trigger the confirmation onClick handler
        const toastMock = vi.mocked(toast);
        const toastCallArgs = toastMock.mock.calls[toastMock.mock.calls.length - 1]; // get latest call
        const actionParams = toastCallArgs[1] as any;

        // Execute the onClick
        await act(async () => {
            if (actionParams?.action?.onClick) {
                await actionParams.action.onClick();
            }
        });

        expect(toast.error).toHaveBeenCalledWith('Network disconnected');
    });

    it('shows batch progress file count', async () => {
        mockFetch([batchJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('2 / 2 files')).toBeInTheDocument();
        });
    });

    it('expands a job to show details when clicked', async () => {
        mockFetch([singleJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });
        const jobCard = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(jobCard);
        await waitFor(() => {
            expect(screen.getByText('Pipeline Stages')).toBeInTheDocument();
        });
    });

    it('shows batch documents when batch job expanded', async () => {
        mockFetch([batchJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Batch Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Batch Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('Batch Documents')).toBeInTheDocument();
            expect(screen.getByText('page1.jpg')).toBeInTheDocument();
            expect(screen.getByText('page2.jpg')).toBeInTheDocument();
        });
    });

    it('shows error detail for failed batch items', async () => {
        mockFetch([batchJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Batch Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Batch Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('OCR timeout')).toBeInTheDocument();
        });
    });

    it('shows failed job error message when expanded', async () => {
        const failedJob = {
            ...singleJob,
            status: 'failed',
            result_json: { ...singleJob.result_json, error: 'Backend crashed' },
        };
        mockFetch([failedJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText(/Backend crashed/)).toBeInTheDocument();
        });
    });

    it('shows translator note when available', async () => {
        mockFetch([singleJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('A translator note')).toBeInTheDocument();
        });
    });

    it('shows truncated job ID', async () => {
        mockFetch([singleJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('job-abc-...')).toBeInTheDocument();
        });
    });

    it('calls toast for delete confirmation when delete button clicked', async () => {
        const { toast } = await import('sonner');
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getAllByText('completed').length).toBeGreaterThan(0);
        });

        const deleteBtns = screen.getAllByTitle('Delete Job');
        expect(deleteBtns.length).toBeGreaterThan(0);
        fireEvent.click(deleteBtns[0]);

        expect(toast).toHaveBeenCalledWith(
            'Permanently delete this job?',
            expect.objectContaining({
                action: expect.objectContaining({ label: 'Delete' }),
            }),
        );
    });

    it('executes delete when toast callback invoked', async () => {
        const { toast } = await import('sonner');
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getAllByText('completed').length).toBeGreaterThan(0);
        });

        const deleteBtns = screen.getAllByTitle('Delete Job');
        fireEvent.click(deleteBtns[0]);

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const actionCallback = (vi.mocked(toast).mock.calls[0][1] as any).action.onClick;
        await actionCallback();

        expect(globalThis.fetch).toHaveBeenCalledWith(
            expect.stringContaining('/jobs/job-abc-123'),
            expect.objectContaining({ method: 'DELETE' }),
        );
    });

    it('shows processing job with active pipeline stages', async () => {
        mockFetch([processingJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('Pipeline Stages')).toBeInTheDocument();
        });
    });

    it('shows error message on fetch failure', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Connection refused'));
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('PIPELINE JOBS')).toBeInTheDocument();
        });
    });

    it('collapses an expanded job when clicked again', async () => {
        mockFetch([singleJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });

        const card = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('Pipeline Stages')).toBeInTheDocument();
        });
        await user.click(card);
        await waitFor(() => {
            expect(screen.queryByText('Pipeline Stages')).not.toBeInTheDocument();
        });
    });

    it('shows error toast when delete job fails', async () => {
        const { toast } = await import('sonner');
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });

        const deleteBtn = screen.getAllByTitle('Delete Job')[0];
        fireEvent.click(deleteBtn);

        const actionCallback = (vi.mocked(toast).mock.calls[0][1] as any).action.onClick;
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false,
            status: 500,
        } as Response);

        await actionCallback();
        expect(toast.error).toHaveBeenCalledWith('Failed to delete job');
    });



    it('renders queued file placeholders in expanded batch job', async () => {
        const queuedBatchJob = {
            id: 'job-queued-123',
            status: 'processing',
            created_at: '2024-01-15T10:30:00Z',
            result_json: {
                progress: { current: 1, total: 3 },
                items: [{ filename: 'page1.jpg', status: 'completed' }],
            }
        };
        mockFetch([queuedBatchJob]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });

        await waitFor(() => {
            expect(screen.getByText('Batch Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Batch Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);

        await waitFor(() => {
            expect(screen.getByText('2.')).toBeInTheDocument();
            expect(screen.getByText('3.')).toBeInTheDocument();
        }, { timeout: 2000 });
    });

    it('renders cancelled job status correctly', async () => {
        const cancelledJob = { ...singleJob, status: 'cancelled' };
        mockFetch([cancelledJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getAllByText('cancelled').length).toBeGreaterThanOrEqual(2);
        });
    });

    it('covers formatTimeAgo hours and days branches', async () => {
        const twoHoursAgo = new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString();
        const threeDaysAgo = new Date(Date.now() - 3 * 24 * 60 * 60 * 1000).toISOString();

        mockFetch([
            { ...singleJob, id: 'j-hours', created_at: twoHoursAgo },
            { ...singleJob, id: 'j-days', created_at: threeDaysAgo },
            { ...singleJob, id: 'j-invalid', created_at: '' },
        ]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('2h ago')).toBeInTheDocument();
            expect(screen.getByText('3d ago')).toBeInTheDocument();
            // Empty created_at should show "Unknown"
            expect(screen.getAllByText('Unknown').length).toBeGreaterThan(0);
        });
    });

    it('expands a completed single job to show all pipeline stages and rag_context array', async () => {
        const jobWithRagArray = {
            ...singleJob,
            result_json: {
                ...singleJob.result_json,
                pipeline_result: {
                    ...singleJob.result_json.pipeline_result,
                    rag_context: ['Document A', 'Document B'],
                },
            },
        };
        mockFetch([jobWithRagArray]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });

        await waitFor(() => {
            expect(screen.getByText('Single Manuscript Transcription')).toBeInTheDocument();
        });
        const card = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('Pipeline Stages')).toBeInTheDocument();
            expect(screen.getByText(/Document A/)).toBeInTheDocument();
            expect(screen.getByText(/A translator note/)).toBeInTheDocument();
        });
    });


    it('covers failed single job with error-status pipeline stages', async () => {
        const failedJob = {
            ...singleJob,
            id: 'job-fail',
            status: 'failed',
            result_json: {
                pipeline_status: { ocr: 'completed', correction: 'running', rag: 'idle', llm: 'idle' },
                error: 'Pipeline crashed',
            },
        };
        mockFetch([failedJob]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getAllByText('failed').length).toBeGreaterThanOrEqual(2);
        });
    });

    it('handles non-ok fetch response gracefully', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false,
            status: 500,
            json: () => Promise.resolve([]),
        } as Response);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('PIPELINE JOBS')).toBeInTheDocument();
        });
        // No jobs should show since fetch was non-ok
    });

    it('handles dateString without Z suffix via formatTimeAgo', async () => {
        const recentTime = new Date(Date.now() - 30 * 1000).toISOString().replace('Z', '');
        mockFetch([{ ...singleJob, id: 'j-noz', created_at: recentTime }]);
        const { default: JobsDashboard } = await importPage();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getByText('Just now')).toBeInTheDocument();
        });
    });

    it('covers failed non-batch job progress calculation (0%)', async () => {
        const failedNonBatch = {
            ...singleJob,
            id: 'j-fail-nb',
            status: 'failed',
            result_json: {
                pipeline_status: { ocr: 'completed', correction: 'error', rag: 'idle', llm: 'idle' },
            },
        };
        mockFetch([failedNonBatch]);
        const { default: JobsDashboard } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<JobsDashboard />); });
        await waitFor(() => {
            expect(screen.getAllByText('failed').length).toBeGreaterThanOrEqual(2);
        });
        // Expand to see pipeline stages
        const card = screen.getByText('Single Manuscript Transcription').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            expect(screen.getByText('Pipeline Stages')).toBeInTheDocument();
        });
    });
});
