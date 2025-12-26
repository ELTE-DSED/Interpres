'use client';

import { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import ReactMarkdown from 'react-markdown';

interface Prompt {
    id: number;
    title: string;
    content: string;
    created_at: string;
}

const API_URL = 'http://localhost:8001';

export default function PromptsPage() {
    const [prompts, setPrompts] = useState<Prompt[]>([]);
    const [loading, setLoading] = useState(true);
    const [token, setToken] = useState<string | null>(null);
    const [newTitle, setNewTitle] = useState('');
    const [newContent, setNewContent] = useState('');
    const [saving, setSaving] = useState(false);
    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null);
    const [editingId, setEditingId] = useState<number | null>(null);
    const [editTitle, setEditTitle] = useState('');
    const [editContent, setEditContent] = useState('');

    useEffect(() => {
        const savedToken = localStorage.getItem('auth_token');
        if (savedToken) {
            setToken(savedToken);
        }
    }, []);

    const fetchPrompts = useCallback(async () => {
        if (!token) {
            setLoading(false);
            return;
        }

        try {
            const res = await fetch(`${API_URL}/prompts`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) {
                const data = await res.json();
                setPrompts(data.prompts);
            }
        } catch (error) {
            console.error('Failed to fetch prompts:', error);
        } finally {
            setLoading(false);
        }
    }, [token]);

    useEffect(() => {
        fetchPrompts();
    }, [fetchPrompts]);

    const handleSavePrompt = async () => {
        if (!newTitle.trim() || !newContent.trim() || !token) return;

        setSaving(true);
        try {
            const res = await fetch(`${API_URL}/prompts`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({ title: newTitle, content: newContent }),
            });
            if (res.ok) {
                setNewTitle('');
                setNewContent('');
                fetchPrompts();
            }
        } catch (error) {
            console.error('Failed to save prompt:', error);
        } finally {
            setSaving(false);
        }
    };

    const handleDeletePrompt = async (id: number) => {
        if (!token) return;

        try {
            const res = await fetch(`${API_URL}/prompts/${id}`, {
                method: 'DELETE',
                headers: { Authorization: `Bearer ${token}` },
            });
            if (res.ok) {
                setDeleteConfirmId(null);
                fetchPrompts();
            }
        } catch (error) {
            console.error('Failed to delete prompt:', error);
        }
    };

    const handleEditPrompt = async (id: number) => {
        if (!token || !editTitle.trim() || !editContent.trim()) return;

        try {
            const res = await fetch(`${API_URL}/prompts/${id}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    Authorization: `Bearer ${token}`,
                },
                body: JSON.stringify({ title: editTitle, content: editContent }),
            });
            if (res.ok) {
                setEditingId(null);
                fetchPrompts();
            }
        } catch (error) {
            console.error('Failed to update prompt:', error);
        }
    };

    const startEdit = (prompt: Prompt) => {
        setEditingId(prompt.id);
        setEditTitle(prompt.title);
        setEditContent(prompt.content);
    };

    const handleUsePrompt = (content: string) => {
        // Store in session storage for the main page to pick up
        sessionStorage.setItem('selected_prompt', content);
        window.location.href = '/';
    };

    if (!token) {
        return (
            <div
                className="min-h-screen flex items-center justify-center p-6"
                style={{
                    background: 'linear-gradient(180deg, rgba(26, 21, 16, 0.95) 0%, rgba(26, 21, 16, 0.85) 100%)',
                }}
            >
                <div className="text-center p-8 rounded-lg" style={{ background: 'rgba(61, 41, 20, 0.8)', border: '1px solid rgba(201, 162, 39, 0.3)' }}>
                    <h2 className="text-xl mb-4" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                        🔒 Authentication Required
                    </h2>
                    <p className="mb-4" style={{ color: '#d4c5a9', fontFamily: 'Cormorant Garamond, serif' }}>
                        Sign in to access thy prompt gallery.
                    </p>
                    <Link
                        href="/"
                        className="px-6 py-2 rounded"
                        style={{
                            background: 'linear-gradient(135deg, #722f37 0%, #8b3a42 100%)',
                            color: '#f5f0e6',
                            fontFamily: 'Cinzel, serif',
                        }}
                    >
                        ← Return to Main Page
                    </Link>
                </div>
            </div>
        );
    }

    return (
        <div
            className="min-h-screen p-6 md:p-8"
            style={{
                background: 'linear-gradient(180deg, rgba(26, 21, 16, 0.95) 0%, rgba(26, 21, 16, 0.85) 100%)',
            }}
        >
            {/* Header */}
            <div className="max-w-4xl mx-auto mb-8">
                <div className="flex items-center justify-between">
                    <h1 className="text-2xl md:text-3xl" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                        📜 Prompt Gallery
                    </h1>
                    <Link
                        href="/"
                        className="px-4 py-2 rounded transition-all hover:scale-105"
                        style={{
                            background: 'rgba(61, 41, 20, 0.8)',
                            border: '1px solid rgba(201, 162, 39, 0.3)',
                            color: '#c9a227',
                            fontFamily: 'Cinzel, serif',
                        }}
                    >
                        ← Back
                    </Link>
                </div>
                <p className="mt-2 text-sm" style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                    Store and reuse thy most common translation queries
                </p>
            </div>

            {/* Add New Prompt Form */}
            <div className="max-w-4xl mx-auto mb-8">
                <div
                    className="p-6 rounded-lg"
                    style={{
                        background: 'rgba(61, 41, 20, 0.8)',
                        border: '1px solid rgba(201, 162, 39, 0.3)',
                    }}
                >
                    <h2 className="text-lg mb-4" style={{ fontFamily: 'Cinzel, serif', color: '#f5f0e6' }}>
                        ✍ Add New Prompt
                    </h2>
                    <div className="space-y-4">
                        <div>
                            <label className="block text-sm mb-2" style={{ color: '#c9a227', fontFamily: 'Cinzel, serif' }}>
                                Title
                            </label>
                            <input
                                type="text"
                                value={newTitle}
                                onChange={(e) => setNewTitle(e.target.value)}
                                placeholder="e.g., Medieval Latin Translation"
                                className="w-full px-4 py-2 rounded focus:outline-none"
                                style={{
                                    background: 'rgba(26, 21, 16, 0.6)',
                                    border: '1px solid rgba(201, 162, 39, 0.3)',
                                    color: '#f5f0e6',
                                    fontFamily: 'Cormorant Garamond, serif',
                                }}
                            />
                        </div>
                        <div>
                            <label className="block text-sm mb-2" style={{ color: '#c9a227', fontFamily: 'Cinzel, serif' }}>
                                Prompt Content
                            </label>
                            <textarea
                                value={newContent}
                                onChange={(e) => setNewContent(e.target.value)}
                                placeholder="e.g., Translate this medieval Latin manuscript to modern English..."
                                rows={4}
                                className="w-full px-4 py-2 rounded focus:outline-none resize-none"
                                style={{
                                    background: 'rgba(26, 21, 16, 0.6)',
                                    border: '1px solid rgba(201, 162, 39, 0.3)',
                                    color: '#f5f0e6',
                                    fontFamily: 'Cormorant Garamond, serif',
                                }}
                            />
                        </div>
                        <button
                            onClick={handleSavePrompt}
                            disabled={saving || !newTitle.trim() || !newContent.trim()}
                            className="px-6 py-2 rounded font-semibold transition-all hover:scale-105 disabled:opacity-50 disabled:hover:scale-100"
                            style={{
                                background: 'linear-gradient(135deg, #722f37 0%, #8b3a42 100%)',
                                color: '#f5f0e6',
                                fontFamily: 'Cinzel, serif',
                                border: '1px solid rgba(201, 162, 39, 0.4)',
                            }}
                        >
                            {saving ? 'Saving...' : '✓ Save Prompt'}
                        </button>
                    </div>
                </div>
            </div>

            {/* Prompts List */}
            <div className="max-w-4xl mx-auto">
                <h2 className="text-lg mb-4" style={{ fontFamily: 'Cinzel, serif', color: '#f5f0e6' }}>
                    📚 Saved Prompts ({prompts.length})
                </h2>

                {loading ? (
                    <div className="text-center py-8" style={{ color: '#8b7355' }}>Loading...</div>
                ) : prompts.length === 0 ? (
                    <div
                        className="text-center py-8 rounded-lg"
                        style={{
                            background: 'rgba(61, 41, 20, 0.6)',
                            border: '1px solid rgba(201, 162, 39, 0.2)',
                        }}
                    >
                        <p style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                            No prompts saved yet. Add thy first prompt above!
                        </p>
                    </div>
                ) : (
                    <div className="space-y-4">
                        {prompts.map((prompt) => (
                            <div
                                key={prompt.id}
                                className="p-4 rounded-lg transition-all"
                                style={{
                                    background: 'rgba(61, 41, 20, 0.8)',
                                    border: '1px solid rgba(201, 162, 39, 0.3)',
                                }}
                            >
                                {editingId === prompt.id ? (
                                    // Edit Mode
                                    <div className="space-y-3">
                                        <input
                                            type="text"
                                            value={editTitle}
                                            onChange={(e) => setEditTitle(e.target.value)}
                                            className="w-full px-3 py-2 rounded focus:outline-none"
                                            style={{
                                                background: 'rgba(26, 21, 16, 0.6)',
                                                border: '1px solid rgba(201, 162, 39, 0.5)',
                                                color: '#f5f0e6',
                                                fontFamily: 'Cinzel, serif',
                                            }}
                                        />
                                        <textarea
                                            value={editContent}
                                            onChange={(e) => setEditContent(e.target.value)}
                                            rows={4}
                                            className="w-full px-3 py-2 rounded focus:outline-none resize-none"
                                            style={{
                                                background: 'rgba(26, 21, 16, 0.6)',
                                                border: '1px solid rgba(201, 162, 39, 0.5)',
                                                color: '#f5f0e6',
                                                fontFamily: 'Cormorant Garamond, serif',
                                            }}
                                        />
                                        <div className="flex gap-2">
                                            <button
                                                onClick={() => handleEditPrompt(prompt.id)}
                                                className="px-4 py-2 rounded text-sm transition-all hover:scale-105"
                                                style={{
                                                    background: 'rgba(107, 142, 35, 0.4)',
                                                    border: '1px solid rgba(107, 142, 35, 0.6)',
                                                    color: '#9bc53d',
                                                    fontFamily: 'Cinzel, serif',
                                                }}
                                            >
                                                ✓ Save
                                            </button>
                                            <button
                                                onClick={() => setEditingId(null)}
                                                className="px-4 py-2 rounded text-sm transition-all hover:scale-105"
                                                style={{
                                                    background: 'rgba(139, 115, 85, 0.3)',
                                                    border: '1px solid rgba(139, 115, 85, 0.5)',
                                                    color: '#8b7355',
                                                    fontFamily: 'Cinzel, serif',
                                                }}
                                            >
                                                ✕ Cancel
                                            </button>
                                        </div>
                                    </div>
                                ) : (
                                    // View Mode
                                    <div className="flex items-start justify-between gap-4">
                                        <div className="flex-1">
                                            <h3 className="text-base font-semibold mb-2" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                                                {prompt.title}
                                            </h3>
                                            <div
                                                className="text-sm mb-3 prose prose-invert prose-sm max-w-none"
                                                style={{ color: '#d4c5a9', fontFamily: 'Cormorant Garamond, serif' }}
                                            >
                                                <ReactMarkdown>{prompt.content}</ReactMarkdown>
                                            </div>
                                            <p className="text-xs" style={{ color: '#6b5a45' }}>
                                                Created: {new Date(prompt.created_at).toLocaleDateString()}
                                            </p>
                                        </div>
                                        <div className="flex flex-col gap-2">
                                            <button
                                                onClick={() => handleUsePrompt(prompt.content)}
                                                className="px-4 py-2 rounded text-sm transition-all hover:scale-105 hover:brightness-110"
                                                style={{
                                                    background: 'rgba(107, 142, 35, 0.3)',
                                                    border: '1px solid rgba(107, 142, 35, 0.5)',
                                                    color: '#9bc53d',
                                                    fontFamily: 'Cinzel, serif',
                                                }}
                                            >
                                                Use →
                                            </button>
                                            <button
                                                onClick={() => startEdit(prompt)}
                                                className="px-4 py-2 rounded text-sm transition-all hover:scale-105 hover:brightness-110"
                                                style={{
                                                    background: 'rgba(201, 162, 39, 0.2)',
                                                    border: '1px solid rgba(201, 162, 39, 0.4)',
                                                    color: '#c9a227',
                                                    fontFamily: 'Cinzel, serif',
                                                }}
                                            >
                                                Edit
                                            </button>
                                            {deleteConfirmId === prompt.id ? (
                                                <div className="flex gap-1">
                                                    <button
                                                        onClick={() => handleDeletePrompt(prompt.id)}
                                                        className="px-2 py-1 rounded text-xs transition-all hover:scale-105"
                                                        style={{ background: 'rgba(114, 47, 55, 0.6)', color: '#f5f0e6' }}
                                                    >
                                                        ✓
                                                    </button>
                                                    <button
                                                        onClick={() => setDeleteConfirmId(null)}
                                                        className="px-2 py-1 rounded text-xs transition-all hover:scale-105"
                                                        style={{ background: 'rgba(139, 115, 85, 0.3)', color: '#8b7355' }}
                                                    >
                                                        ✕
                                                    </button>
                                                </div>
                                            ) : (
                                                <button
                                                    onClick={() => setDeleteConfirmId(prompt.id)}
                                                    className="px-4 py-2 rounded text-sm transition-all hover:scale-105 hover:brightness-110"
                                                    style={{
                                                        background: 'rgba(114, 47, 55, 0.3)',
                                                        border: '1px solid rgba(114, 47, 55, 0.5)',
                                                        color: '#a55050',
                                                        fontFamily: 'Cinzel, serif',
                                                    }}
                                                >
                                                    Delete
                                                </button>
                                            )}
                                        </div>
                                    </div>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

