"use client";

import React, { useRef, useEffect } from 'react';
import { SavedPrompt } from '@/lib/types';

interface PromptInputProps {
    prompt: string;
    setPrompt: (prompt: string) => void;
    savedPrompts: SavedPrompt[];
    isAuthenticated: boolean;
    loading: boolean;
}

export const PromptInput: React.FC<PromptInputProps> = ({
    prompt,
    setPrompt,
    savedPrompts,
    isAuthenticated,
    loading,
}) => {
    const promptTextareaRef = useRef<HTMLTextAreaElement>(null);

    // Auto-resize when prompt changes externally (e.g., from saved prompts)
    useEffect(() => {
        if (promptTextareaRef.current) {
            promptTextareaRef.current.style.height = 'auto';
            promptTextareaRef.current.style.height = Math.max(128, promptTextareaRef.current.scrollHeight) + 'px';
        }
    }, [prompt]);

    return (
        <div
            className="rounded-lg p-5"
            style={{
                background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                border: '1px solid rgba(201, 162, 39, 0.3)',
                boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
            }}
        >
            <label className="flex items-center gap-2 mb-3 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                <span>✍</span> Enter Thy Query
            </label>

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
                ref={promptTextareaRef}
                value={prompt}
                onChange={(e) => {
                    setPrompt(e.target.value);
                    // Auto-resize
                    if (promptTextareaRef.current) {
                        promptTextareaRef.current.style.height = 'auto';
                        promptTextareaRef.current.style.height = Math.max(128, promptTextareaRef.current.scrollHeight) + 'px';
                    }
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
        </div>
    );
};
