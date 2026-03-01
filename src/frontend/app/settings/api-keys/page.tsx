"use client";

import { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import { API_URL } from "@/lib/types";
import PageHeader from "@/components/PageHeader";

import UserMenu from "@/components/UserMenu";
import { useUser } from "@/lib/hooks";
interface ApiKeyItem {
    id: number;
    provider: string;
    name: string;
    masked_key: string;
    is_active: boolean;
    created_at: string;
}

const PROVIDERS = [
    { id: "gemini", name: "Google Gemini", description: "For LLM and OCR" },
    { id: "openai", name: "OpenAI", description: "For GPT models" },
];

export default function ApiKeysPage() {
    const [keys, setKeys] = useState<ApiKeyItem[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // Add key form state
    const [showAddForm, setShowAddForm] = useState(false);
    const [newKeyProvider, setNewKeyProvider] = useState("gemini");
    const [newKeyName, setNewKeyName] = useState("");
    const [newKeyValue, setNewKeyValue] = useState("");
    const [saving, setSaving] = useState(false);
    const { handleLogin } = useUser();


    const fetchKeys = useCallback(async () => {
        try {
            const res = await fetch(`${API_URL}/user/api-keys/all`, {
                credentials: "include",
            });

            if (res.status === 401) {
                setError("Please log in to manage API keys");
                return;
            }

            if (!res.ok) throw new Error("Failed to fetch API keys");

            const data = await res.json();
            setKeys(data);
        } catch (err) {
            setError(err instanceof Error ? err.message : "An error occurred");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchKeys();
    }, [fetchKeys]);

    const handleAddKey = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!newKeyValue.trim()) return;

        setSaving(true);
        try {
            const res = await fetch(`${API_URL}/user/api-keys/${newKeyProvider}`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                credentials: "include",
                body: JSON.stringify({
                    api_key: newKeyValue,
                    name: newKeyName || "Default",
                    set_active: true,
                }),
            });

            if (!res.ok) throw new Error("Failed to save API key");

            setShowAddForm(false);
            setNewKeyName("");
            setNewKeyValue("");
            fetchKeys();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to save");
        } finally {
            setSaving(false);
        }
    };

    const handleActivateKey = async (keyId: number) => {
        try {
            const res = await fetch(`${API_URL}/user/api-keys/activate`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                credentials: "include",
                body: JSON.stringify({ key_id: keyId }),
            });

            if (!res.ok) throw new Error("Failed to activate key");
            fetchKeys();
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to activate");
        }
    };

    const handleDeleteKey = (keyId: number) => {
        toast("Delete API Key?", {
            description: "Are you sure you want to delete this key?",
            action: {
                label: "Delete",
                onClick: async () => {
                    try {
                        const res = await fetch(`${API_URL}/user/api-keys/id/${keyId}`, {
                            method: "DELETE",
                            credentials: "include",
                        });

                        if (!res.ok) throw new Error("Failed to delete key");
                        fetchKeys();
                        toast.success("Key deleted");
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

    // Group keys by provider
    const keysByProvider = keys.reduce((acc, key) => {
        if (!acc[key.provider]) acc[key.provider] = [];
        acc[key.provider].push(key);
        return acc;
    }, {} as Record<string, ApiKeyItem[]>);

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
                <div className="flex items-center justify-between mb-8">
                    <PageHeader title="CLAVES API" />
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
                        API KEYS
                    </h1>
                    <p className="text-lg md:text-xl italic" style={{ color: 'var(--parchment-mid)', fontFamily: "var(--font-cormorant), serif" }}>
                        Manage your API keys for external services.
                    </p>

                    {/* Gold divider */}
                    <div
                        className="max-w-xs mx-auto mt-4 mb-8 h-0.5"
                        style={{ background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)' }}
                    />

                    {!error && (
                        <div className="flex justify-center">
                            <button
                                onClick={() => setShowAddForm(true)}
                                className="flex items-center gap-2 px-6 py-3 bg-[var(--gold)]/10 border border-[var(--gold)]/50 rounded-lg text-[var(--gold)] hover:bg-[var(--gold)]/20 transition-all font-semibold"
                                style={{ fontFamily: "'Cinzel', serif" }}
                            >
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                                </svg>
                                Add Key
                            </button>
                        </div>
                    )}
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

                {/* Add Key Modal */}
                {showAddForm && (
                    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" onClick={() => setShowAddForm(false)}>
                        <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" />
                        <div
                            className="relative w-full max-w-md rounded-xl bg-gradient-to-br from-[#2a2015] to-[#1a1510] border border-[var(--gold)]/30 p-6"
                            onClick={(e) => e.stopPropagation()}
                        >
                            <h2 className="text-xl text-[var(--gold)] mb-4" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                Add New API Key
                            </h2>

                            <form onSubmit={handleAddKey} className="space-y-4">
                                {/* Provider Select */}
                                <div>
                                    <label className="block text-sm text-[var(--parchment-dark)] mb-1">Provider</label>
                                    <select
                                        value={newKeyProvider}
                                        onChange={(e) => setNewKeyProvider(e.target.value)}
                                        className="input-scholarly"
                                    >
                                        {PROVIDERS.map((p) => (
                                            <option key={p.id} value={p.id}>{p.name}</option>
                                        ))}
                                    </select>
                                </div>

                                {/* Name */}
                                <div>
                                    <label className="block text-sm text-[var(--parchment-dark)] mb-1">Label (optional)</label>
                                    <input
                                        type="text"
                                        value={newKeyName}
                                        onChange={(e) => setNewKeyName(e.target.value)}
                                        placeholder="e.g., Personal, Work, Project X"
                                        className="input-scholarly"
                                    />
                                </div>

                                {/* API Key */}
                                <div>
                                    <label className="block text-sm text-[var(--parchment-dark)] mb-1">API Key</label>
                                    <input
                                        type="password"
                                        value={newKeyValue}
                                        onChange={(e) => setNewKeyValue(e.target.value)}
                                        placeholder="Enter your API key"
                                        className="input-scholarly"
                                        required
                                    />
                                </div>

                                {/* Buttons */}
                                <div className="flex gap-3 pt-2">
                                    <button
                                        type="button"
                                        onClick={() => setShowAddForm(false)}
                                        className="btn-secondary flex-1"
                                    >
                                        Cancel
                                    </button>
                                    <button
                                        type="submit"
                                        disabled={saving || !newKeyValue.trim()}
                                        className="btn-primary flex-1 disabled:opacity-50"
                                    >
                                        {saving ? "Saving..." : "Save Key"}
                                    </button>
                                </div>
                            </form>
                        </div>
                    </div>
                )}

                {/* Keys List */}
                {!loading && !error && (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        {PROVIDERS.map((provider) => (
                            <div key={provider.id} className="card-scholarly">
                                <div className="flex items-center gap-3 mb-4">
                                    <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-[var(--gold)]/20 to-[var(--deep-brown)] flex items-center justify-center">
                                        <svg className="w-5 h-5 text-[var(--gold)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
                                        </svg>
                                    </div>
                                    <div>
                                        <h3 className="text-lg text-[var(--gold)]" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                            {provider.name}
                                        </h3>
                                        <p className="text-xs text-[var(--parchment-dark)]">{provider.description}</p>
                                    </div>
                                </div>

                                {/* Keys for this provider */}
                                {keysByProvider[provider.id]?.length > 0 ? (
                                    <div className="space-y-2">
                                        {keysByProvider[provider.id].map((key) => (
                                            <div
                                                key={key.id}
                                                className={`
                                                flex items-center justify-between p-3 rounded-lg
                                                ${key.is_active
                                                        ? "bg-[var(--gold)]/10 border border-[var(--gold)]/30"
                                                        : "bg-[var(--ink)]/30 border border-transparent"
                                                    }
                                            `}
                                            >
                                                <div className="flex items-center gap-3">
                                                    {/* Active indicator */}
                                                    <div className={`w-2 h-2 rounded-full ${key.is_active ? "bg-green-500" : "bg-gray-500"}`} />

                                                    <div>
                                                        <div className="flex items-center gap-2">
                                                            <span className="text-[var(--parchment)] font-medium">{key.name}</span>
                                                            {key.is_active && (
                                                                <span className="px-2 py-0.5 text-xs rounded bg-green-900/50 text-green-300">Active</span>
                                                            )}
                                                        </div>
                                                        <span className="text-xs text-[var(--parchment-dark)] font-mono">{key.masked_key}</span>
                                                    </div>
                                                </div>

                                                {/* Actions */}
                                                <div className="flex items-center gap-2">
                                                    {!key.is_active && (
                                                        <button
                                                            onClick={() => handleActivateKey(key.id)}
                                                            className="px-3 py-1 text-sm rounded border border-[var(--border-ornate)] text-[var(--parchment)] hover:border-[var(--gold)] hover:text-[var(--gold)] transition-colors"
                                                        >
                                                            Activate
                                                        </button>
                                                    )}
                                                    <button
                                                        onClick={() => handleDeleteKey(key.id)}
                                                        className="p-1.5 rounded text-red-400 hover:bg-red-900/30 transition-colors"
                                                    >
                                                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                                        </svg>
                                                    </button>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <div className="text-center py-6 text-[var(--parchment-dark)]">
                                        <p>No keys configured</p>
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
