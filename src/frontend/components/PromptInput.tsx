"use client";

import React, { useRef, useEffect, useState } from 'react';
import { SavedPrompt, API_URL } from '@/lib/types';
import { authFetch } from '@/lib/auth';
import { toast } from 'sonner';

interface PromptInputProps {
    prompt: string;
    setPrompt: (prompt: string) => void;
    savedPrompts: SavedPrompt[];
    isAuthenticated: boolean;
    loading: boolean;
    onPromptSaved?: () => void; // Optional callback to refresh prompts
}

export const PromptInput: React.FC<PromptInputProps> = ({
    prompt,
    setPrompt,
    savedPrompts,
    isAuthenticated,
    loading,
    onPromptSaved,
}) => {
    const promptTextareaRef = useRef<HTMLTextAreaElement>(null);
    const [isSavingUserPrompt, setIsSavingUserPrompt] = useState(false);
    const [newPromptTitle, setNewPromptTitle] = useState("");
    const [isSaving, setIsSaving] = useState(false);

    const adjustHeight = () => {
        if (promptTextareaRef.current) {
            promptTextareaRef.current.style.height = 'auto';
            promptTextareaRef.current.style.height = Math.max(128, promptTextareaRef.current.scrollHeight) + 'px';
        }
    };

    // Auto-resize when prompt changes externally (e.g., from saved prompts)
    useEffect(() => {
        adjustHeight();
    }, [prompt]);

    const handleSavePrompt = async () => {
        if (!newPromptTitle.trim() || !prompt.trim()) return;

        setIsSaving(true);
        try {
            const res = await authFetch(`${API_URL}/prompts`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ title: newPromptTitle.trim(), content: prompt.trim() }),
            });

            if (!res.ok) throw new Error("Failed to save prompt");

            toast.success("Prompt saved to gallery!");
            setIsSavingUserPrompt(false);
            setNewPromptTitle("");
            if (onPromptSaved) onPromptSaved();
        } catch (err) {
            toast.error("Failed to save prompt. Please try again.");
            console.error(err);
        } finally {
            setIsSaving(false);
        }
    };

    return (
        <div
            className="rounded-lg p-5"
            style={{
                background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                border: '1px solid rgba(201, 162, 39, 0.3)',
                boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
            }}
        >
            <div className="flex items-center justify-between mb-3">
                <label htmlFor="prompt-query" className="flex items-center gap-2 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                    <span>✍</span> Enter Thy Query
                </label>
                {isAuthenticated && prompt.trim() && (
                    <button
                        onClick={() => setIsSavingUserPrompt(true)}
                        className="text-xs hover:text-[var(--gold)] transition-colors"
                        style={{ color: 'rgba(201, 162, 39, 0.7)', fontFamily: 'Cinzel, serif' }}
                        disabled={loading}
                    >
                        + Save prompt
                    </button>
                )}
            </div>

            {/* Prompt Picker - Only show if user has saved prompts */}
            {isAuthenticated && savedPrompts.length > 0 && (
                <div className="mb-3">
                    <select
                        value=""
                        onChange={(e) => {
                            const selected = savedPrompts.find(p => p.id === parseInt(e.target.value));
                            if (selected) setPrompt(selected.content);
                        }}
                        disabled={loading}
                        className={`w-full px-3 py-2 rounded-lg text-sm focus:outline-none appearance-none ${loading ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`}
                        style={{
                            background: 'rgba(107, 142, 35, 0.2)',
                            border: '1px solid rgba(107, 142, 35, 0.4)',
                            color: '#9bc53d',
                            fontFamily: 'Cormorant Garamond, serif',
                            backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%239bc53d'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E")`,
                            backgroundRepeat: 'no-repeat',
                            backgroundPosition: 'right 8px center',
                            backgroundSize: '16px',
                        }}
                    >
                        <option value="" disabled style={{ background: '#3d2914' }}>📚 Select from saved prompts...</option>
                        {savedPrompts.map(p => (
                            <option key={p.id} value={p.id} style={{ background: '#3d2914' }}>
                                {p.title}
                            </option>
                        ))}
                    </select>
                </div>
            )}

            <textarea
                id="prompt-query"
                ref={promptTextareaRef}
                value={prompt}
                onChange={(e) => {
                    setPrompt(e.target.value);
                    adjustHeight();
                }}
                disabled={loading}
                placeholder="e.g., Translate this medieval Latin manuscript..."
                className={`w-full rounded-lg p-4 text-sm resize-none focus:outline-none ${loading ? 'cursor-not-allowed opacity-60' : ''}`}
                style={{
                    background: 'rgba(26, 21, 16, 0.6)',
                    border: '1px solid rgba(201, 162, 39, 0.3)',
                    color: '#f5f0e6',
                    fontFamily: 'Cormorant Garamond, serif',
                    fontSize: '16px',
                    minHeight: '128px',
                    overflow: 'hidden',
                }}
            />

            {/* Save Prompt Modal */}
            {isSavingUserPrompt && (
                <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
                    <div
                        className="rounded-lg p-6 max-w-sm w-full"
                        style={{
                            background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.95) 0%, rgba(43, 24, 16, 0.95) 100%)',
                            border: '1px solid rgba(201, 162, 39, 0.5)',
                            boxShadow: '0 8px 32px rgba(0, 0, 0, 0.5)',
                        }}
                    >
                        <h3 className="text-lg font-bold mb-4" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                            Save Prompt
                        </h3>

                        <div className="space-y-4">
                            <div>
                                <label htmlFor="prompt-title" className="block text-sm font-medium mb-1 text-[var(--parchment-dark)]">Title</label>
                                <input
                                    id="prompt-title"
                                    type="text"
                                    value={newPromptTitle}
                                    onChange={(e) => setNewPromptTitle(e.target.value)}
                                    placeholder="e.g., General Translation"
                                    className="w-full px-3 py-2 rounded-lg text-sm bg-black/30 border border-[#c9a227]/30 text-[#f5f0e6] focus:outline-none focus:border-[#c9a227]/70"
                                />
                            </div>

                            <div className="flex gap-3 mt-6">
                                <button
                                    onClick={() => { setIsSavingUserPrompt(false); setNewPromptTitle(""); }}
                                    className="flex-1 py-2 px-4 rounded-lg text-sm hover:bg-black/20"
                                    style={{ color: '#f5f0e6', border: '1px solid rgba(245, 240, 230, 0.2)' }}
                                >
                                    Cancel
                                </button>
                                <button
                                    onClick={handleSavePrompt}
                                    disabled={!newPromptTitle.trim() || isSaving}
                                    className="flex-1 py-2 px-4 rounded-lg text-sm font-medium disabled:opacity-50"
                                    style={{
                                        background: 'linear-gradient(135deg, #722f37 0%, #8b3a42 100%)',
                                        color: '#f5f0e6',
                                        border: '1px solid rgba(201, 162, 39, 0.4)'
                                    }}
                                >
                                    {isSaving ? "Saving..." : "Save"}
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};
