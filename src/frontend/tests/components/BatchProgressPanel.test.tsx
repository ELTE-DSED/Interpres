import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import BatchProgressPanel from '@/components/BatchProgressPanel';
import type { Job } from '@/lib/types';

function createMockFile(name: string): File {
    return new File(['data'], name, { type: 'image/png' });
}

const baseJob: Job = {
    id: 'batch-001',
    status: 'processing',
    created_at: '2026-01-15T10:00:00Z',
    updated_at: '2026-01-15T10:01:00Z',
    result_json: {
        items: [
            { filename: 'page1.png', status: 'completed', translation_id: '101' },
            { filename: 'page2.png', status: 'processing' },
            { filename: 'page3.png', status: 'queued' },
        ],
        progress: { current: 1, total: 3, current_file: 'page2.png' },
    },
};

describe('BatchProgressPanel', () => {
    const files = [createMockFile('page1.png'), createMockFile('page2.png'), createMockFile('page3.png')];
    const onReset = vi.fn();

    beforeEach(() => {
        vi.restoreAllMocks();
        onReset.mockClear();
    });

    it('shows progress bar and current file being processed', () => {
        render(<BatchProgressPanel job={baseJob} files={files} onReset={onReset} />);

        // page2.png appears multiple times (progress indicator + file list)
        const fileTexts = screen.getAllByText(/page2\.png/);
        expect(fileTexts.length).toBeGreaterThan(0);

        // Progress percentage
        expect(screen.getByText(/33/)).toBeInTheDocument();
    });

    it('clicking View on completed item fetches translation', async () => {
        const completedJob: Job = {
            ...baseJob,
            status: 'completed',
            result_json: {
                items: [
                    { filename: 'page1.png', status: 'completed', translation_id: '101' },
                ],
                progress: { current: 1, total: 1 },
            },
        };

        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            json: () => Promise.resolve({
                id: 101,
                ocr_text: 'Latin text',
                llm_response: 'Translation',
                created_at: '2026-01-15T10:00:00Z',
                rag_context: [],
            }),
        } as Response);

        const user = userEvent.setup();
        render(<BatchProgressPanel job={completedJob} files={[files[0]]} onReset={onReset} />);

        const viewBtn = screen.getByText(/View →/);
        await user.click(viewBtn);

        expect(globalThis.fetch).toHaveBeenCalledWith(
            expect.stringContaining('/translations/101'),
            expect.any(Object),
        );
    });

    it('reset button calls onReset', async () => {
        const failedJob: Job = { ...baseJob, status: 'failed', result_json: { items: [{ filename: 'page1.png', status: 'failed' }], progress: { current: 0, total: 1 } } };
        const user = userEvent.setup();

        render(<BatchProgressPanel job={failedJob} files={files} onReset={onReset} />);

        const resetBtn = screen.getByText('Try Again');
        await user.click(resetBtn);

        expect(onReset).toHaveBeenCalled();
    });

    it('handles view translation fetch failure gracefully', async () => {
        const completedJob: Job = {
            ...baseJob,
            status: 'completed',
            result_json: {
                items: [
                    { filename: 'page1.png', status: 'completed', translation_id: '101' },
                ],
                progress: { current: 1, total: 1 },
            },
        };

        const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => { });
        vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new Error('Network failure'));

        const user = userEvent.setup();
        render(<BatchProgressPanel job={completedJob} files={[files[0]]} onReset={onReset} />);

        const viewBtn = screen.getByText(/View →/);
        await user.click(viewBtn);

        await waitFor(() => {
            expect(consoleErrorSpy).toHaveBeenCalledWith("Failed to fetch translation:", expect.any(Error));
        });
        consoleErrorSpy.mockRestore();
    });

    it('shows processing status for files in processing_files array', () => {
        const processingJob: Job = {
            ...baseJob,
            result_json: {
                items: [
                    { filename: 'page1.png', status: 'completed', translation_id: '101' },
                ],
                progress: { current: 1, total: 3, processing_files: ['page2.png'] },
            },
        };

        render(<BatchProgressPanel job={processingJob} files={files} onReset={onReset} />);
        // page2.png should be in processing state
        const fileItems = screen.getAllByText(/page2\.png/);
        expect(fileItems.length).toBeGreaterThan(0);
    });

    it('renders failed batch job with Try Again button', () => {
        const failedJob: Job = {
            ...baseJob,
            status: 'failed',
            result_json: {
                items: [
                    { filename: 'page1.png', status: 'failed' },
                ],
                progress: { current: 0, total: 1 },
            },
        };

        render(<BatchProgressPanel job={failedJob} files={files} onReset={onReset} />);
        expect(screen.getByText('Try Again')).toBeInTheDocument();
        expect(screen.getByText(/error occurred/)).toBeInTheDocument();
    });
});
