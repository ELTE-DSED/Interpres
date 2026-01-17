"use client";

import { useState } from "react";

interface User {
    id: string;
    email: string;
    name?: string;
    picture?: string;
    api_keys: Record<string, boolean>;
}

interface UserMenuProps {
    user: User | null;
    onLogin: () => void;
    onLogout: () => void;
    onOpenSettings: () => void;
}

export default function UserMenu({ user, onLogin, onLogout, onOpenSettings }: UserMenuProps) {
    const [isOpen, setIsOpen] = useState(false);

    if (!user) {
        return (
            <button
                onClick={onLogin}
                className="flex items-center gap-2 px-4 py-2 rounded-lg transition-all hover:scale-105"
                style={{
                    background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                    border: '1px solid rgba(201, 162, 39, 0.4)',
                    color: '#c9a227',
                    fontFamily: 'Cinzel, serif',
                }}
            >
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                    <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                    <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                    <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                </svg>
                Sign In
            </button>
        );
    }

    return (
        <div className="relative">
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="flex items-center gap-3 px-3 py-2 rounded-lg transition-all"
                style={{
                    background: 'rgba(61, 41, 20, 0.6)',
                    border: '1px solid rgba(201, 162, 39, 0.3)',
                }}
            >
                {user.picture ? (
                    <img
                        src={user.picture}
                        alt={user.name || "User"}
                        className="w-8 h-8 rounded-full"
                        style={{ border: '2px solid rgba(201, 162, 39, 0.5)' }}
                    />
                ) : (
                    <div
                        className="w-8 h-8 rounded-full flex items-center justify-center text-sm"
                        style={{ background: 'rgba(201, 162, 39, 0.3)', color: '#c9a227' }}
                    >
                        {user.email[0].toUpperCase()}
                    </div>
                )}
                <span className="text-sm hidden md:block" style={{ color: '#d4c5a9', fontFamily: 'Cormorant Garamond, serif' }}>
                    {user.name || user.email.split('@')[0]}
                </span>
                <svg
                    className={`w-4 h-4 transition-transform ${isOpen ? 'rotate-180' : ''}`}
                    style={{ color: '#8b7355' }}
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                >
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
            </button>

            {isOpen && (
                <div
                    className="absolute right-0 mt-2 w-64 rounded-lg shadow-xl z-50"
                    style={{
                        background: 'rgba(43, 24, 16, 0.98)',
                        border: '1px solid rgba(201, 162, 39, 0.3)',
                    }}
                >
                    {/* User info */}
                    <div className="px-4 py-3" style={{ borderBottom: '1px solid rgba(201, 162, 39, 0.2)' }}>
                        <p className="text-sm font-medium" style={{ color: '#f5f0e6', fontFamily: 'Cinzel, serif' }}>
                            {user.name || "Scholar"}
                        </p>
                        <p className="text-xs" style={{ color: '#8b7355' }}>{user.email}</p>
                    </div>

                    {/* Settings */}
                    <a
                        href="/settings/api-keys"
                        onClick={() => setIsOpen(false)}
                        className="w-full px-4 py-3 text-left text-sm hover:bg-black/20 transition-colors flex items-center gap-2"
                        style={{ color: '#d4c5a9', fontFamily: 'Cinzel, serif', borderBottom: '1px solid rgba(201, 162, 39, 0.2)' }}
                    >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
                        </svg>
                        API Keys
                    </a>

                    {/* Switch Account */}
                    <button
                        onClick={() => { setIsOpen(false); onLogout(); onLogin(); }}
                        className="w-full px-4 py-3 text-left text-sm hover:bg-black/20 transition-colors flex items-center gap-2"
                        style={{ color: '#d4c5a9', fontFamily: 'Cinzel, serif', borderBottom: '1px solid rgba(201, 162, 39, 0.2)' }}
                    >
                        Switch Account
                    </button>

                    {/* Logout */}
                    <button
                        onClick={() => { setIsOpen(false); onLogout(); }}
                        className="w-full px-4 py-3 text-left text-sm hover:bg-black/20 transition-colors"
                        style={{ color: '#722f37', fontFamily: 'Cinzel, serif' }}
                    >
                        Sign Out
                    </button>
                </div>
            )}
        </div>
    );
}
