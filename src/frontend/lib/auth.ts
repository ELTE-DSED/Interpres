/**
 * Token-based auth utilities.
 * Token is stored in localStorage and sent via Authorization header.
 */

const TOKEN_KEY = "access_token";

export function getToken(): string | null {
    if (typeof window === "undefined") return null;
    return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
    localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
    localStorage.removeItem(TOKEN_KEY);
}

/**
 * Authenticated fetch wrapper.
 * Adds Authorization: Bearer header if token exists.
 */
export function authFetch(url: string | URL, init?: RequestInit): Promise<Response> {
    const token = getToken();
    const headers = new Headers(init?.headers);

    if (token) {
        headers.set("Authorization", `Bearer ${token}`);
    }

    return fetch(url, { ...init, headers });
}
