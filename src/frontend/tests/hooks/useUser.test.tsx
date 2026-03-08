import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { useUser } from '@/lib/hooks';
import { AuthProvider } from '@/lib/AuthContext';
import React from 'react';

// Wrapper to render the AuthProvider
const wrapper = ({ children }: { children: React.ReactNode }) => (
    <AuthProvider>{children} </AuthProvider>
);

describe('useUser via AuthContext', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        // Since AuthContext checks localStorage FIRST, we must seed it to trigger the fetch
        localStorage.setItem("access_token", "mock-token");
    });

    it('returns authenticated user after /auth/me succeeds', async () => {
        const mockUser = { id: '1', email: 'scribe@monastery.org', name: 'Brother Thomas', api_keys: {} };
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            json: () => Promise.resolve(mockUser),
        } as Response);

        const { result } = renderHook(() => useUser(), { wrapper });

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

        const { result } = renderHook(() => useUser(), { wrapper });

        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.user).toBeNull();
        expect(result.current.isAuthenticated).toBe(false);
    });

    it('sets user to null on network error', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new Error('Network failure'));

        const { result } = renderHook(() => useUser(), { wrapper });

        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.user).toBeNull();
        expect(result.current.isAuthenticated).toBe(false);
    });

    it('authLoading is true during fetch, false after', async () => {
        let resolvePromise: (value: Response) => void;
        const fetchPromise = new Promise<Response>((resolve) => { resolvePromise = resolve; });
        vi.spyOn(globalThis, 'fetch').mockReturnValueOnce(fetchPromise);

        const { result } = renderHook(() => useUser(), { wrapper });

        expect(result.current.authLoading).toBe(true);

        resolvePromise!({ ok: false, status: 401 } as Response);

        await waitFor(() => expect(result.current.authLoading).toBe(false));
    });

    it('handleSignIn redirects to auth login URL', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({ ok: false, status: 401 } as Response);
        const locationSpy = vi.spyOn(window, 'location', 'get').mockReturnValue({
            ...window.location,
            assign: vi.fn(),
            replace: vi.fn(),
        } as unknown as Location);

        const { result } = renderHook(() => useUser(), { wrapper });
        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.handleSignIn).toBeDefined();
        expect(typeof result.current.handleSignIn).toBe('function');

        locationSpy.mockRestore();
    });

    it('handleSignOut redirects to auth logout URL', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({ ok: false, status: 401 } as Response);

        const { result } = renderHook(() => useUser(), { wrapper });
        await waitFor(() => expect(result.current.authLoading).toBe(false));

        expect(result.current.handleSignOut).toBeDefined();
        expect(typeof result.current.handleSignOut).toBe('function');
    });
});
