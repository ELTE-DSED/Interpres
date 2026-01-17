"use client";

import { useState, useEffect, useCallback } from "react";

interface Prompt {
    id: number;
    title: string;
    content: string;
    created_at: string;
}

const API_URL = "http://localhost:8001";

export default function PromptsPage() {
    const [prompts, setPrompts] = useState<Prompt[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // Create/Edit form state
    const [showForm, setShowForm] = useState(false);
    const [editingId, setEditingId] = useState<number | null>(null);
    const [formTitle, setFormTitle] = useState("");
    const [formContent, setFormContent] = useState("");
    const [saving, setSaving] = useState(false);

    const fetchPrompts = useCallback(async () => {
        try {
            const token = localStorage.getItem("auth_token");
            if (!token) {
                setError("Please log in to manage your prompts");
                setLoading(false);
                return;
            }

            const res = await fetch(`${API_URL}/prompts`, {
                headers: { Authorization: `Bearer ${token}` },
            });

            if (res.status === 401) {
                setError("Please log in to manage your prompts");
                return;
            }

            if (!res.ok) throw new Error("Failed to fetch prompts");

            const data = await res.json();
            setPrompts(data);
        } catch (err) {
            setError(err instanceof Error ? err.message : "An error occurred");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchPrompts();
    }, [fetchPrompts]);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!formTitle.trim() || !formContent.trim()) return;

        setSaving(true);
        try {
            const token = localStorage.getItem("auth_token");
            const url = editingId
                ? `${API_URL}/prompts/${editingId}`
                : `${API_URL}/prompts`;

            const res = await fetch(url, {
                method: editingId ? "PUT" : "POST",
                headers: {
                    Authorization: `Bearer ${token}`,
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    title: formTitle,
                    content: formContent,
                }),
            });

            if (!res.ok) throw new Error("Failed to save prompt");

            setShowForm(false);
            setEditingId(null);
            setFormTitle("");
            setFormContent("");
            fetchPrompts();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to save");
        } finally {
            setSaving(false);
        }
    };

    const handleEdit = (prompt: Prompt) => {
        setEditingId(prompt.id);
        setFormTitle(prompt.title);
        setFormContent(prompt.content);
        setShowForm(true);
    };

    const handleDelete = async (id: number) => {
        if (!confirm("Are you sure you want to delete this prompt?")) return;

        try {
            const token = localStorage.getItem("auth_token");
            const res = await fetch(`${API_URL}/prompts/${id}`, {
                method: "DELETE",
                headers: { Authorization: `Bearer ${token}` },
            });

            if (!res.ok) throw new Error("Failed to delete prompt");
            fetchPrompts();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to delete");
        }
    };

    const handleNewPrompt = () => {
        setEditingId(null);
        setFormTitle("");
        setFormContent("");
        setShowForm(true);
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
        <div className="max-w-5xl mx-auto">
            {/* Header */}
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1
                        className="text-3xl text-[var(--gold)]"
                        style={{ fontFamily: "var(--font-cinzel), 'Cinzel', serif" }}
                    >
                        Prompt Library
                    </h1>
                    <p className="text-[var(--parchment-dark)] mt-1" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                        Saved templates for manuscript transcription
                    </p>
                </div>

                <button onClick={handleNewPrompt} className="btn-primary flex items-center gap-2">
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                    </svg>
                    New Prompt
                </button>
            </div>

            {/* Error */}
            {error && (
                <div className="mb-6 p-4 rounded-lg bg-red-900/30 border border-red-700 text-red-200">
                    {error}
                </div>
            )}

            {/* Loading */}
            {loading && (
                <div className="flex items-center justify-center py-20">
                    <div className="spinner" />
                </div>
            )}

            {/* Create/Edit Modal */}
            {showForm && (
                <div
                    className="fixed flex items-center justify-center p-4"
                    style={{
                        top: 0,
                        left: 0,
                        right: 0,
                        bottom: 0,
                        backgroundColor: 'rgba(0, 0, 0, 0.85)',
                        zIndex: 9999,
                    }}
                    onClick={() => setShowForm(false)}
                >
                    <div
                        className="w-full max-w-2xl rounded-xl shadow-2xl"
                        style={{
                            background: 'linear-gradient(135deg, #2a2015 0%, #1a1510 100%)',
                            border: '2px solid rgba(201, 162, 39, 0.5)',
                            maxHeight: '90vh',
                            overflow: 'hidden',
                        }}
                        onClick={(e) => e.stopPropagation()}
                    >
                        {/* Modal Header */}
                        <div
                            className="px-6 py-4 rounded-t-xl flex items-center justify-between"
                            style={{
                                borderBottom: '1px solid rgba(201, 162, 39, 0.3)',
                                background: 'rgba(201, 162, 39, 0.1)'
                            }}
                        >
                            <h2
                                className="text-xl"
                                style={{
                                    color: '#c9a227',
                                    fontFamily: "'Cinzel', serif",
                                    fontWeight: 600
                                }}
                            >
                                {editingId ? "Edit Prompt" : "Create New Prompt"}
                            </h2>
                            <button
                                type="button"
                                onClick={() => setShowForm(false)}
                                style={{
                                    padding: '8px',
                                    borderRadius: '8px',
                                    background: 'transparent',
                                    border: 'none',
                                    color: '#8b7355',
                                    cursor: 'pointer',
                                }}
                            >
                                <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                </svg>
                            </button>
                        </div>

                        {/* Modal Body */}
                        <form onSubmit={handleSubmit} className="p-6 space-y-5">
                            {/* Title Field */}
                            <div>
                                <label
                                    className="block mb-2 text-sm font-medium"
                                    style={{ color: '#d4c5a9', fontFamily: "'Cinzel', serif" }}
                                >
                                    Title
                                </label>
                                <input
                                    type="text"
                                    value={formTitle}
                                    onChange={(e) => setFormTitle(e.target.value)}
                                    placeholder="e.g., Latin Translation, Paleography Analysis"
                                    required
                                    autoFocus
                                    style={{
                                        width: '100%',
                                        padding: '12px 16px',
                                        borderRadius: '8px',
                                        background: 'rgba(26, 21, 16, 0.9)',
                                        border: '1px solid rgba(201, 162, 39, 0.4)',
                                        color: '#f5f0e6',
                                        fontSize: '16px',
                                        fontFamily: "'Cormorant Garamond', serif",
                                    }}
                                />
                            </div>

                            {/* Content Field */}
                            <div>
                                <label
                                    className="block mb-2 text-sm font-medium"
                                    style={{ color: '#d4c5a9', fontFamily: "'Cinzel', serif" }}
                                >
                                    Prompt Content
                                </label>
                                <textarea
                                    value={formContent}
                                    onChange={(e) => setFormContent(e.target.value)}
                                    placeholder="Enter your prompt template here..."
                                    required
                                    rows={8}
                                    style={{
                                        width: '100%',
                                        padding: '12px 16px',
                                        borderRadius: '8px',
                                        background: 'rgba(26, 21, 16, 0.9)',
                                        border: '1px solid rgba(201, 162, 39, 0.4)',
                                        color: '#f5f0e6',
                                        fontSize: '16px',
                                        fontFamily: "'Cormorant Garamond', serif",
                                        resize: 'vertical',
                                        minHeight: '160px',
                                    }}
                                />
                            </div>

                            {/* Buttons */}
                            <div className="flex gap-4 pt-2">
                                <button
                                    type="button"
                                    onClick={() => setShowForm(false)}
                                    style={{
                                        flex: 1,
                                        padding: '12px 24px',
                                        borderRadius: '8px',
                                        background: 'transparent',
                                        border: '1px solid rgba(201, 162, 39, 0.4)',
                                        color: '#d4c5a9',
                                        fontFamily: "'Cinzel', serif",
                                        fontSize: '14px',
                                        cursor: 'pointer',
                                    }}
                                >
                                    Cancel
                                </button>
                                <button
                                    type="submit"
                                    disabled={saving || !formTitle.trim() || !formContent.trim()}
                                    style={{
                                        flex: 1,
                                        padding: '12px 24px',
                                        borderRadius: '8px',
                                        background: 'linear-gradient(135deg, #c9a227 0%, #8b7355 100%)',
                                        border: 'none',
                                        color: '#1a1510',
                                        fontFamily: "'Cinzel', serif",
                                        fontSize: '14px',
                                        fontWeight: 600,
                                        cursor: saving ? 'not-allowed' : 'pointer',
                                        opacity: saving || !formTitle.trim() || !formContent.trim() ? 0.5 : 1,
                                    }}
                                >
                                    {saving ? "Saving..." : editingId ? "Update" : "Create"}
                                </button>
                            </div>
                        </form>
                    </div>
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
                    <button onClick={handleNewPrompt} className="btn-primary">
                        Create Your First Prompt
                    </button>
                </div>
            )}

            {/* Prompts Grid */}
            {!loading && !error && prompts.length > 0 && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {prompts.map((prompt) => (
                        <div
                            key={prompt.id}
                            className="group card-scholarly hover:border-[var(--gold)]/50 transition-all duration-300 cursor-pointer"
                            onClick={() => handleEdit(prompt)}
                        >
                            {/* Header */}
                            <div className="flex items-start justify-between mb-3">
                                <h3 className="text-lg text-[var(--gold)]" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                    {prompt.title}
                                </h3>

                                {/* Actions */}
                                <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleEdit(prompt);
                                        }}
                                        className="p-1.5 rounded text-[var(--parchment-dark)] hover:text-[var(--gold)] hover:bg-[var(--deep-brown)] transition-colors"
                                    >
                                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                                        </svg>
                                    </button>
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            handleDelete(prompt.id);
                                        }}
                                        className="p-1.5 rounded text-red-400 hover:bg-red-900/30 transition-colors"
                                    >
                                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                        </svg>
                                    </button>
                                </div>
                            </div>

                            {/* Content preview */}
                            <p
                                className="text-[var(--parchment)] text-sm leading-relaxed mb-4 line-clamp-3"
                                style={{ fontFamily: "var(--font-cormorant), serif" }}
                            >
                                {prompt.content}
                            </p>

                            {/* Footer */}
                            <div className="flex items-center justify-between text-xs text-[var(--parchment-dark)]">
                                <span>{formatDate(prompt.created_at)}</span>
                                <span className="flex items-center gap-1 text-[var(--gold)]/60 group-hover:text-[var(--gold)] transition-colors">
                                    <span>Edit</span>
                                    <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                                    </svg>
                                </span>
                            </div>

                            {/* Decorative corner */}
                            <div className="absolute bottom-0 right-0 w-6 h-6 opacity-10">
                                <svg viewBox="0 0 24 24" fill="var(--gold)">
                                    <path d="M0 24V0h24c-13.255 0-24 10.745-24 24z" />
                                </svg>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
