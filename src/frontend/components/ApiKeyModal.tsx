"use client";

import { useState, useEffect } from "react";

interface ApiKeyModalProps {
    isOpen: boolean;
    onClose: () => void;
    savedKeys: Record<string, boolean>;
    token: string;
    onKeysUpdated: () => void;
}

const API_URL = "http://localhost:8000";

const PROVIDERS = [
    { id: "gemini", name: "Google Gemini", placeholder: "AIza..." },
    { id: "openai", name: "OpenAI", placeholder: "sk-..." },
];

export default function ApiKeyModal({ isOpen, onClose, savedKeys, token, onKeysUpdated }: ApiKeyModalProps) {
    const [loading, setLoading] = useState<string | null>(null);
    const [inputs, setInputs] = useState<Record<string, string>>({});
    const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
    const [maskedKeys, setMaskedKeys] = useState<Record<string, string>>({});
    const [showKeys, setShowKeys] = useState<Record<string, boolean>>({});

    // Fetch masked keys when modal opens
    useEffect(() => {
        if (isOpen && token) {
            fetch(`${API_URL}/user/api-keys/masked`, {
                headers: { Authorization: `Bearer ${token}` },
            })
                .then(res => res.json())
                .then(data => setMaskedKeys(data))
                .catch(() => setMaskedKeys({}));
        }
    }, [isOpen, token]);

    if (!isOpen) return null;

    const handleSave = async (provider: string) => {
        const apiKey = inputs[provider];
        if (!apiKey?.trim()) return;

        setLoading(provider);
        setMessage(null);

        try {
            const res = await fetch(`${API_URL}/user/api-keys/${provider}`, {
                method: "POST",
                headers: {
                    "Authorization": `Bearer ${token}`,
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({ api_key: apiKey }),
            });

            if (!res.ok) throw new Error("Failed to save");

            setInputs(prev => ({ ...prev, [provider]: "" }));
            setMessage({ type: "success", text: `${provider.toUpperCase()} key saved!` });
            onKeysUpdated();
            // Refresh masked keys
            const maskedRes = await fetch(`${API_URL}/user/api-keys/masked`, {
                headers: { Authorization: `Bearer ${token}` },
            });
            const maskedData = await maskedRes.json();
            setMaskedKeys(maskedData);
        } catch {
            setMessage({ type: "error", text: "Failed to save key" });
        } finally {
            setLoading(null);
        }
    };

    const handleDelete = async (provider: string) => {
        setLoading(provider);
        setMessage(null);

        try {
            const res = await fetch(`${API_URL}/user/api-keys/${provider}`, {
                method: "DELETE",
                headers: { "Authorization": `Bearer ${token}` },
            });

            if (!res.ok) throw new Error("Failed to delete");

            setMessage({ type: "success", text: `${provider.toUpperCase()} key deleted` });
            setMaskedKeys(prev => {
                const updated = { ...prev };
                delete updated[provider];
                return updated;
            });
            onKeysUpdated();
        } catch {
            setMessage({ type: "error", text: "Failed to delete key" });
        } finally {
            setLoading(null);
        }
    };

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
            {/* Backdrop */}
            <div
                className="absolute inset-0 bg-black/70 backdrop-blur-sm"
                onClick={onClose}
            />

            {/* Modal */}
            <div
                className="relative w-full max-w-md mx-4 rounded-lg shadow-2xl"
                style={{
                    background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.98) 0%, rgba(43, 24, 16, 0.98) 100%)',
                    border: '1px solid rgba(201, 162, 39, 0.4)',
                }}
            >
                {/* Header */}
                <div
                    className="flex items-center justify-between px-6 py-4"
                    style={{ borderBottom: '1px solid rgba(201, 162, 39, 0.3)' }}
                >
                    <h2 className="text-xl font-semibold" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                        ⚙ API Keys
                    </h2>
                    <button
                        onClick={onClose}
                        className="text-2xl hover:opacity-70 transition-opacity"
                        style={{ color: '#8b7355' }}
                    >
                        ×
                    </button>
                </div>

                {/* Content */}
                <div className="px-6 py-5 space-y-5">
                    {message && (
                        <div
                            className="px-4 py-2 rounded text-sm"
                            style={{
                                background: message.type === "success" ? 'rgba(107, 142, 35, 0.2)' : 'rgba(139, 69, 69, 0.2)',
                                border: `1px solid ${message.type === "success" ? 'rgba(107, 142, 35, 0.5)' : 'rgba(139, 69, 69, 0.5)'}`,
                                color: message.type === "success" ? '#9bc53d' : '#e57373',
                            }}
                        >
                            {message.text}
                        </div>
                    )}

                    {PROVIDERS.map(provider => (
                        <div key={provider.id}>
                            <label
                                className="block mb-2 text-sm font-medium"
                                style={{ fontFamily: 'Cinzel, serif', color: '#d4c5a9' }}
                            >
                                {provider.name}
                                {savedKeys[provider.id] && (
                                    <span className="ml-2 text-xs" style={{ color: '#6b8e23' }}>✓ Saved</span>
                                )}
                            </label>

                            {/* Show masked key if exists */}
                            {maskedKeys[provider.id] && (
                                <div className="flex items-center gap-2 mb-2">
                                    <span
                                        className="flex-1 px-3 py-2 rounded text-sm font-mono"
                                        style={{
                                            background: 'rgba(107, 142, 35, 0.15)',
                                            border: '1px solid rgba(107, 142, 35, 0.3)',
                                            color: '#9bc53d',
                                        }}
                                    >
                                        {showKeys[provider.id] ? maskedKeys[provider.id] : '••••••••••••'}
                                    </span>
                                    <button
                                        onClick={() => setShowKeys(prev => ({ ...prev, [provider.id]: !prev[provider.id] }))}
                                        className="px-2 py-2 rounded text-xs"
                                        style={{
                                            background: 'rgba(201, 162, 39, 0.2)',
                                            color: '#c9a227',
                                        }}
                                    >
                                        {showKeys[provider.id] ? '🙈' : '👁'}
                                    </button>
                                </div>
                            )}

                            <div className="flex gap-2">
                                <input
                                    type="password"
                                    placeholder={savedKeys[provider.id] ? "Enter new key to update..." : provider.placeholder}
                                    value={inputs[provider.id] || ""}
                                    onChange={(e) => setInputs(prev => ({ ...prev, [provider.id]: e.target.value }))}
                                    className="flex-1 px-4 py-2.5 rounded-lg text-sm focus:outline-none"
                                    style={{
                                        background: 'rgba(26, 21, 16, 0.8)',
                                        border: '1px solid rgba(201, 162, 39, 0.3)',
                                        color: '#f5f0e6',
                                        fontFamily: 'monospace',
                                    }}
                                />

                                <button
                                    onClick={() => handleSave(provider.id)}
                                    disabled={!inputs[provider.id]?.trim() || loading === provider.id}
                                    className="px-4 py-2 rounded-lg text-sm font-medium transition-all disabled:opacity-50"
                                    style={{
                                        background: 'linear-gradient(135deg, #722f37 0%, #8b3a42 100%)',
                                        color: '#f5f0e6',
                                        fontFamily: 'Cinzel, serif',
                                    }}
                                >
                                    {loading === provider.id ? "..." : "Save"}
                                </button>

                                {savedKeys[provider.id] && (
                                    <button
                                        onClick={() => handleDelete(provider.id)}
                                        disabled={loading === provider.id}
                                        className="px-3 py-2 rounded-lg text-sm transition-all hover:opacity-80"
                                        style={{
                                            background: 'rgba(139, 69, 69, 0.3)',
                                            color: '#e57373',
                                            border: '1px solid rgba(139, 69, 69, 0.4)',
                                        }}
                                    >
                                        ✕
                                    </button>
                                )}
                            </div>
                        </div>
                    ))}

                    <p className="text-xs mt-4" style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                        Your API keys are encrypted and stored securely. They are used when you select API-based models.
                    </p>
                </div>
            </div>
        </div>
    );
}

