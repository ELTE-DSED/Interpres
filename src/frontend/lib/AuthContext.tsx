"use client";

import { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { User, API_URL } from "./types";
import { authFetch, clearToken, getToken } from "./auth";

interface AuthContextType {
    user: User | null;
    authLoading: boolean;
    isAuthenticated: boolean;
    handleLogin: () => void;
    handleLogout: () => void;
    refreshUser: () => void;
}

const AuthContext = createContext<AuthContextType>({
    user: null,
    authLoading: true,
    isAuthenticated: false,
    handleLogin: () => { },
    handleLogout: () => { },
    refreshUser: () => { },
});

export function AuthProvider({ children }: { children: ReactNode }) {
    const [user, setUser] = useState<User | null>(null);
    const [authLoading, setAuthLoading] = useState(true);

    const fetchUser = () => {
        const token = getToken();
        if (!token) {
            setUser(null);
            setAuthLoading(false);
            return;
        }

        authFetch(`${API_URL}/auth/me`)
            .then(res => res.ok ? res.json() : Promise.reject())
            .then(data => {
                setUser(data);
                setAuthLoading(false);
            })
            .catch(() => {
                clearToken();
                setUser(null);
                setAuthLoading(false);
            });
    };

    useEffect(() => {
        fetchUser();
    }, []);

    const handleLogin = () => {
        window.location.href = `${API_URL}/auth/login`;
    };

    const handleLogout = () => {
        clearToken();
        setUser(null);
        window.location.href = "/";
    };

    return (
        <AuthContext.Provider value={{
            user,
            authLoading,
            isAuthenticated: !!user,
            handleLogin,
            handleLogout,
            refreshUser: fetchUser,
        }}>
            {children}
        </AuthContext.Provider>
    );
}

export function useUser() {
    return useContext(AuthContext);
}
