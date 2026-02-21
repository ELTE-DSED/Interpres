"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { API_URL } from "@/lib/types";
import PageHeader from "@/components/PageHeader";
import UserMenu from "@/components/UserMenu";
import { useUser } from "@/lib/hooks";

interface Prompt {
    id: number;
    title: string;
    content: string;
    created_at: string;
}


export default function PromptsPage() {
    const [prompts, setPrompts] = useState<Prompt[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const { handleLogin } = useUser();

    const fetchPrompts = useCallback(async () => {
        try {
            const res = await fetch(`${API_URL}/prompts`, {
                credentials: "include",
            });

            if (res.status === 401) {
                setError("Please log in to manage your prompts");
                return;
            }

            if (!res.ok) throw new Error("Failed to fetch prompts");

            const data = await res.json();
            // Backend returns { prompts: [...] }
            setPrompts(data.prompts || data);
        } catch (err) {
            setError(err instanceof Error ? err.message : "An error occurred");
        } finally {
            setLoading(false);
        }
    }, []);


    useEffect(() => {
        fetchPrompts();
    }, [fetchPrompts]);

    const handleDelete = (id: number) => {
        toast("Delete this prompt?", {
            description: "This action cannot be undone.",
            action: {
                label: "Delete",
                onClick: async () => {
                    try {
                        const res = await fetch(`${API_URL}/prompts/${id}`, {
                            method: "DELETE",
                            credentials: "include",
                        });

                        if (!res.ok) throw new Error("Failed to delete prompt");
                        fetchPrompts();
                        toast.success("Prompt deleted");
                    } catch (err) {
                        toast.error(err instanceof Error ? err.message : "Failed to delete");
                    }
                }
            },
            cancel: {
                label: "Cancel",
                onClick: () => { }
            },
            duration: 5000,
        });
    };

    const formatDate = (dateStr: string) => {
        const date = new Date(dateStr);
        return new Intl.DateTimeFormat("en-US", {
            month: "short",
            day: "numeric",
            year: "numeric",
        }).format(date);
    };

    return (
        <div
            className="min-h-screen relative p-6 md:p-8"
            style={{
                background: `
          linear-gradient(180deg, rgba(26, 21, 16, 0.95) 0%, rgba(26, 21, 16, 0.85) 50%, rgba(26, 21, 16, 0.95) 100%),
          url('/medieval-bg.png')
        `,
                backgroundSize: 'cover',
                backgroundPosition: 'center',
                backgroundAttachment: 'fixed',
            }}
        >
            {/* Ornate corner decorations */}
            <div className="fixed top-0 left-0 w-32 h-32 opacity-30 pointer-events-none"
                style={{
                    background: 'radial-gradient(circle at top left, rgba(201, 162, 39, 0.3) 0%, transparent 70%)',
                }}
            />
            <div className="fixed bottom-0 right-0 w-32 h-32 opacity-30 pointer-events-none"
                style={{
                    background: 'radial-gradient(circle at bottom right, rgba(201, 162, 39, 0.3) 0%, transparent 70%)',
                }}
            />

            <div className="relative z-10 max-w-7xl mx-auto">
                {/* Header */}
                <div className="flex items-center justify-between mb-8">
                    <PageHeader title="INCANTAMENTA" />
                    <UserMenu />
                </div>

                {/* Hero Header */}
                <div className="text-center mb-12">
                    <h1
                        className="text-5xl md:text-6xl font-bold mb-3 tracking-wider"
                        style={{
                            fontFamily: "var(--font-cinzel), 'Cinzel', serif",
                            color: '#c9a227',
                            textShadow: '0 2px 20px rgba(201, 162, 39, 0.3)',
                        }}
                    >
                        PROMPT LIBRARY
                    </h1>
                    <p className="text-lg md:text-xl italic" style={{ color: '#8b7355', fontFamily: "var(--font-cormorant), serif" }}>
                        Saved templates for manuscript transcription.
                    </p>

                    {/* Gold divider */}
                    <div
                        className="max-w-xs mx-auto mt-4 mb-8 h-0.5"
                        style={{ background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)' }}
                    />

                    <div className="flex justify-center">
                        <Link
                            href="/prompts/new"
                            className="flex items-center gap-2 px-6 py-3 bg-[var(--gold)]/10 border border-[var(--gold)]/50 rounded-lg text-[var(--gold)] hover:bg-[var(--gold)]/20 transition-all font-semibold"
                            style={{ fontFamily: "'Cinzel', serif" }}
                        >
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                            </svg>
                            New Prompt
                        </Link>
                    </div>
                </div>

                {/* Error */}
                {error && (
                    <div className="text-center py-20 flex flex-col items-center gap-6">
                        <p className="text-[var(--burgundy)] text-lg">{error}</p>
                        {error.includes("log in") && (
                            <button
                                onClick={handleLogin}
                                className="flex items-center gap-2 px-6 py-3 bg-[var(--gold)]/10 border border-[var(--gold)] rounded-lg text-[var(--gold)] hover:bg-[var(--gold)]/20 transition-all font-semibold"
                                style={{ fontFamily: "var(--font-cinzel), serif" }}
                            >
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3 3V7a3 3 0 013-3h7a3 3 0 013 3v1" />
                                </svg>
                                <span>Log In Now</span>
                            </button>
                        )}
                    </div>
                )}

                {/* Loading */}
                {loading && (
                    <div className="flex items-center justify-center py-20">
                        <div className="spinner" />
                    </div>
                )}

                {/* Empty State */}
                {!loading && !error && prompts.length === 0 && (
                    <div className="text-center py-20">
                        <div className="w-24 h-24 mx-auto mb-6 rounded-full bg-[var(--deep-brown)] flex items-center justify-center">
                            <svg className="w-12 h-12 text-[var(--parchment-dark)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                            </svg>
                        </div>
                        <h3 className="text-xl text-[var(--gold)] mb-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                            No prompts yet
                        </h3>
                        <p className="text-[var(--parchment-dark)] mb-6" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                            Create reusable prompt templates for your transcription work
                        </p>
                        <Link href="/prompts/new" className="btn-primary">
                            Create Your First Prompt
                        </Link>
                    </div>
                )}

                {/* Prompts Grid */}
                {!loading && !error && prompts.length > 0 && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        {prompts.map((prompt) => (
                            <div
                                key={prompt.id}
                                className="group relative card-scholarly hover:border-[var(--gold)]/50 transition-all duration-300"
                            >
                                {/* Header */}
                                <div className="flex items-start justify-between mb-3">
                                    <Link
                                        href={`/prompts/${prompt.id}/edit`}
                                        className="flex-1"
                                    >
                                        <h3 className="text-lg text-[var(--gold)] hover:text-[var(--gold-light)] cursor-pointer transition-colors" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                            {prompt.title}
                                        </h3>
                                    </Link>

                                    {/* Actions */}
                                    <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                        <Link
                                            href={`/prompts/${prompt.id}/edit`}
                                            className="p-1.5 rounded text-[var(--parchment-dark)] hover:text-[var(--gold)] hover:bg-[var(--deep-brown)] transition-colors"
                                        >
                                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                            </svg>
                                        </Link>
                                        <button
                                            onClick={() => handleDelete(prompt.id)}
                                            className="p-1.5 rounded text-red-400 hover:bg-red-900/30 transition-colors"
                                        >
                                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                            </svg>
                                        </button>
                                    </div>
                                </div>

                                {/* Content preview */}
                                <Link href={`/prompts/${prompt.id}/edit`}>
                                    <p
                                        className="text-[var(--parchment)] text-sm leading-relaxed mb-4 line-clamp-3 cursor-pointer"
                                        style={{ fontFamily: "var(--font-cormorant), serif" }}
                                    >
                                        {prompt.content}
                                    </p>
                                </Link>

                                {/* Footer */}
                                <div className="flex items-center justify-between text-xs text-[var(--parchment-dark)]">
                                    <span>{formatDate(prompt.created_at)}</span>
                                    <Link
                                        href={`/prompts/${prompt.id}/edit`}
                                        className="flex items-center gap-1 text-[var(--gold)]/60 hover:text-[var(--gold)] transition-colors"
                                    >
                                        <span>Edit</span>
                                        <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                                        </svg>
                                    </Link>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
