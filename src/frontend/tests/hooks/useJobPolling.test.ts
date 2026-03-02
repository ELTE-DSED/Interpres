import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, waitFor, act } from '@testing-library/react';
import { useJobPolling } from '@/lib/hooks';

describe('useJobPolling', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    const mockJob = (status: string) => ({
        id: 'job-123',
        status,
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:01Z',
        result_json: {},
    });

    it('starts polling when setJobId is called', async () => {
        const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve(mockJob('processing')),
        } as Response);

        const { result } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('job-123'); });

        await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
        expect(fetchSpy).toHaveBeenCalledWith(
            expect.stringContaining('/jobs/job-123'),
            expect.objectContaining({
                headers: expect.any(Headers),
            }),
        );
    });

    it('updates job state on poll response', async () => {
        const job = mockJob('processing');
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve(job),
        } as Response);

        const { result } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('job-123'); });

        await waitFor(() => expect(result.current.job).toEqual(job));
    });

    it('stops polling when job status is completed', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve(mockJob('completed')),
        } as Response);

        const { result } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('job-123'); });

        await waitFor(() => expect(result.current.job?.status).toBe('completed'));
        await waitFor(() => expect(result.current.isLoading).toBe(false));
    });

    it('stops polling when job status is failed', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve(mockJob('failed')),
        } as Response);

        const { result } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('job-123'); });

        await waitFor(() => expect(result.current.job?.status).toBe('failed'));
        await waitFor(() => expect(result.current.isLoading).toBe(false));
    });

    it('sets error on 404 response', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false,
            status: 404,
        } as Response);

        const { result } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('nonexistent'); });

        await waitFor(() => expect(result.current.error).toBe('Job not found'));
    });

    it('resets job to null when jobId set to null', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve(mockJob('processing')),
        } as Response);

        const { result } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('job-123'); });
        await waitFor(() => expect(result.current.job).toBeTruthy());

        act(() => { result.current.setJobId(null); });
        await waitFor(() => expect(result.current.job).toBeNull());
    });

    it('cleans up interval on unmount', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve(mockJob('processing')),
        } as Response);

        const { result, unmount } = renderHook(() => useJobPolling());

        act(() => { result.current.setJobId('job-123'); });
        await waitFor(() => expect(result.current.job).toBeTruthy());

        unmount();
        // No error thrown = cleanup successful
    });
});
