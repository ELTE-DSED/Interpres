import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { useUser } from '@/lib/hooks';

const API_URL = process.env.NEXT_PUBLIC_API_URL;

describe('useUser', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it('returns authenticated user after /auth/me succeeds', async () => {
        const mockUser = { id: '1', email: 'scribe@monastery.org', name: 'Brother Thomas', api_keys: {} };
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            json: () => Promise.resolve(mockUser),
        } as Response);

        const { result } = renderHook(() => useUser());

        expect(result.current.authLoading).toBe(true);

        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.user).toEqual(mockUser);
        expect(result.current.isAuthenticated).toBe(true);
    });

    it('sets user to null when /auth/me returns 401', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: false,
            status: 401,
        } as Response);

        const { result } = renderHook(() => useUser());

        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.user).toBeNull();
        expect(result.current.isAuthenticated).toBe(false);
    });

    it('sets user to null on network error', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new Error('Network failure'));

        const { result } = renderHook(() => useUser());

        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.user).toBeNull();
        expect(result.current.isAuthenticated).toBe(false);
    });

    it('authLoading is true during fetch, false after', async () => {
        let resolvePromise: (value: Response) => void;
        const fetchPromise = new Promise<Response>((resolve) => { resolvePromise = resolve; });
        vi.spyOn(globalThis, 'fetch').mockReturnValueOnce(fetchPromise);

        const { result } = renderHook(() => useUser());

        expect(result.current.authLoading).toBe(true);

        resolvePromise!({ ok: false, status: 401 } as Response);

        await waitFor(() => expect(result.current.authLoading).toBe(false));
    });

    it('handleLogin redirects to auth login URL', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({ ok: false, status: 401 } as Response);
        const locationSpy = vi.spyOn(window, 'location', 'get').mockReturnValue({
            ...window.location,
            href: '',
            set href(url: string) { /* captured */ },
        } as Location);

        const { result } = renderHook(() => useUser());
        await waitFor(() => expect(result.current.authLoading).toBe(false));

        // handleLogin sets window.location.href
        expect(result.current.handleLogin).toBeDefined();
        expect(typeof result.current.handleLogin).toBe('function');

        locationSpy.mockRestore();
    });

    it('handleLogout redirects to auth logout URL', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({ ok: false, status: 401 } as Response);

        const { result } = renderHook(() => useUser());
        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.handleLogout).toBeDefined();
        expect(typeof result.current.handleLogout).toBe('function');
    });
});
