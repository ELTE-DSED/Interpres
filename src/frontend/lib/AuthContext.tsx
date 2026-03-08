"use client";

import { createContext, useContext, useState, useEffect, useCallback, ReactNode } from "react";
import { User, API_URL } from "./types";
import { authFetch, clearToken, getToken } from "./auth";

interface AuthContextType {
    user: User | null;
    authLoading: boolean;
    isAuthenticated: boolean;
    handleSignIn: () => void;
    handleSignOut: () => void;
    refreshUser: () => void;
}

const AuthContext = createContext<AuthContextType>({
    user: null,
    authLoading: true,
    isAuthenticated: false,
    handleSignIn: () => { },
    handleSignOut: () => { },
    refreshUser: () => { },
});

export function AuthProvider({ children }: { children: ReactNode }) {
    const [user, setUser] = useState<User | null>(null);
    const [authLoading, setAuthLoading] = useState(true);

    const fetchUser = useCallback(() => {
        const token = getToken();
        if (!token) {
            queueMicrotask(() => {
                setUser(null);
                setAuthLoading(false);
            });
            return;
        }

        authFetch(`${API_URL}/auth/me`)
            .then(res => {
                if (res.ok) return res.json();
                if (res.status === 401 || res.status === 403) {
                    clearToken();
                }
                return Promise.reject(new Error(`Auth failed with status ${res.status}`));
            })
            .then(data => {
                setUser(data);
                setAuthLoading(false);
            })
            .catch(() => {
                setUser(null);
                setAuthLoading(false);
            });
    }, []);

    useEffect(() => {
        fetchUser();
    }, [fetchUser]);

    const handleSignIn = () => {
        window.location.href = `${API_URL}/auth/login`;
    };

    const handleSignOut = () => {
        clearToken();
        setUser(null);
        window.location.href = "/";
    };

    return (
        <AuthContext.Provider value={{
            user,
            authLoading,
            isAuthenticated: !!user,
            handleSignIn,
            handleSignOut,
            refreshUser: fetchUser,
        }}>
            {children}
        </AuthContext.Provider>
    );
}

export function useUser() {
    return useContext(AuthContext);
}
