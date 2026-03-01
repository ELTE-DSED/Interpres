"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { API_URL } from "@/lib/types";
import PageHeader from "@/components/PageHeader";

import UserMenu from "@/components/UserMenu";

interface Collection {
    id: string;
    name: string;
    description: string | null;
    scope: "global" | "private" | "shared";
    is_enabled: boolean;
    document_count: number;
    created_at: string;
    collection_key: string;
}


export default function LibraryPage() {
    const [collections, setCollections] = useState<Collection[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);

    // New Collection Form State
    const [newCollectionName, setNewCollectionName] = useState("");
    const [newCollectionDescription, setNewCollectionDescription] = useState("");

    const [isCreating, setIsCreating] = useState(false);

    const fetchCollections = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const res = await fetch(`${API_URL}/api/collections/`, {
                credentials: "include",
            });

            if (res.status === 401) {
                setError("Please log in to manage your knowledge library");
                return;
            }

            if (!res.ok) throw new Error("Failed to load collections");

            const data: Collection[] = await res.json();
            setCollections(data);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to load collections");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchCollections();
    }, [fetchCollections]);

    const handleLogin = () => {
        window.location.href = `${API_URL}/auth/login`;
    };

    const handleCreateCollection = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!newCollectionName.trim()) return;

        setIsCreating(true);
        try {
            const res = await fetch(`${API_URL}/api/collections/`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                credentials: "include",
                body: JSON.stringify({
                    name: newCollectionName,
                    description: newCollectionDescription,

                }),
            });

            if (!res.ok) throw new Error("Failed to create collection");

            // Reset form
            setNewCollectionName("");
            setNewCollectionDescription("");

            setIsCreateModalOpen(false);
            fetchCollections();
            toast.success("Collection created successfully");
        } catch (err) {
            console.error(err);
            toast.error("Failed to create collection");
        } finally {
            setIsCreating(false);
        }
    };

    const toggleEnabled = async (id: string, currentState: boolean) => {
        // Optimistic update
        setCollections(cols => cols.map(c => c.id === id ? { ...c, is_enabled: !currentState } : c));

        try {
            const res = await fetch(`${API_URL}/api/collections/${id}`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                },
                credentials: "include",
                body: JSON.stringify({ is_enabled: !currentState })
            });

            if (!res.ok) {
                // Revert
                setCollections(cols => cols.map(c => c.id === id ? { ...c, is_enabled: currentState } : c));
                console.error("Failed to toggle");
                toast.error("Failed to toggle collection status");
            }
        } catch {
            setCollections(cols => cols.map(c => c.id === id ? { ...c, is_enabled: currentState } : c));
            toast.error("Failed to toggle collection status");
        }
    };

    const handleDelete = (id: string, e: React.MouseEvent) => {
        e.preventDefault(); // prevent link click
        e.stopPropagation();

        toast("Delete this collection?", {
            description: "This will permanently delete all documents in it.",
            action: {
                label: "Delete",
                onClick: async () => {
                    try {
                        await fetch(`${API_URL}/api/collections/${id}`, {
                            method: "DELETE",
                            credentials: "include",
                        });
                        fetchCollections();
                        toast.success("Collection deleted");
                    } catch {
                        toast.error("Failed to delete");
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
                    <PageHeader title="BIBLIOTHECA" />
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
                        KNOWLEDGE LIBRARY
                    </h1>
                    <p className="text-lg md:text-xl italic" style={{ color: 'var(--parchment-mid)', fontFamily: "var(--font-cormorant), serif" }}>
                        Manage context collections for RAG translations.
                    </p>

                    {/* Gold divider */}
                    <div
                        className="max-w-xs mx-auto mt-4 mb-8 h-0.5"
                        style={{ background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)' }}
                    />

                    {!error && (
                        <div className="flex justify-center">
                            <button
                                onClick={() => setIsCreateModalOpen(true)}
                                className="flex items-center gap-2 px-6 py-3 bg-[var(--gold)]/10 border border-[var(--gold)]/50 rounded-lg text-[var(--gold)] hover:bg-[var(--gold)]/20 transition-all font-semibold"
                                style={{ fontFamily: "'Cinzel', serif" }}
                            >
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                                </svg>
                                New Collection
                            </button>
                        </div>
                    )}
                </div>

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
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h7a3 3 0 013 3v1" />
                                </svg>
                                <span>Log In Now</span>
                            </button>
                        )}
                    </div>
                )}

                {loading && (
                    <div className="flex items-center justify-center py-20">
                        <div className="w-12 h-12 border-2 border-[var(--gold)]/30 border-t-[var(--gold)] rounded-full animate-spin" />
                    </div>
                )}

                {!loading && (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                        {/* Render Global Collections First */}
                        {collections.filter(c => c.scope === "global").map(c => (
                            <CollectionCard key={c.id} collection={c} onToggle={toggleEnabled} />
                        ))}

                        {/* Render Private Collections */}
                        {collections.filter(c => c.scope !== "global").map(c => (
                            <CollectionCard
                                key={c.id}
                                collection={c}
                                onToggle={toggleEnabled}
                                onDelete={handleDelete}
                            />
                        ))}
                    </div>
                )}

                {/* Create Modal */}
                {isCreateModalOpen && (
                    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
                        <div className="w-full max-w-md bg-[#1a1510] border border-[var(--border-ornate)] rounded-xl p-6 shadow-2xl">
                            <h3 className="text-xl text-[var(--gold)] mb-4" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                Create Collection
                            </h3>
                            <form onSubmit={handleCreateCollection}>
                                <div className="space-y-4">
                                    <div className="mb-4">
                                        <label className="block text-sm text-[var(--parchment-dark)] mb-1">
                                            Collection Name
                                        </label>
                                        <input
                                            type="text"
                                            value={newCollectionName}
                                            onChange={(e) => setNewCollectionName(e.target.value)}
                                            className="w-full bg-[#0d0a07] border border-[var(--border-ornate)] rounded p-2 text-[var(--parchment)] focus:border-[var(--gold)] outline-none"
                                            placeholder="e.g. My Medieval Texts"
                                            required
                                        />
                                    </div>



                                    <div className="mb-4">
                                        <label className="block text-sm text-[var(--parchment-dark)] mb-1">
                                            Description (Optional)
                                        </label>
                                        <textarea
                                            value={newCollectionDescription}
                                            onChange={(e) => setNewCollectionDescription(e.target.value)}
                                            className="w-full bg-[#0d0a07] border border-[var(--border-ornate)] rounded p-2 text-[var(--parchment)] focus:border-[var(--gold)] outline-none"
                                            placeholder="Describe the contents..."
                                            rows={3}
                                        />
                                    </div>
                                </div>
                                <div className="flex justify-end gap-3 mt-6">
                                    <button
                                        type="button"
                                        onClick={() => setIsCreateModalOpen(false)}
                                        className="px-4 py-2 text-[var(--parchment-dark)] hover:text-[var(--parchment)]"
                                    >
                                        Cancel
                                    </button>
                                    <button
                                        type="submit"
                                        disabled={isCreating}
                                        className="px-4 py-2 bg-[var(--gold)] text-[#0d0a07] font-semibold rounded hover:bg-[var(--gold-light)] transition-colors disabled:opacity-50"
                                    >
                                        {isCreating ? "Creating..." : "Create"}
                                    </button>
                                </div>
                            </form>
                        </div>
                    </div>
                )}
            </div>

        </div>

    );
}
function CollectionCard({ collection, onToggle, onDelete }: {
    collection: Collection,
    onToggle: (id: string, current: boolean) => void,
    onDelete?: (id: string, e: React.MouseEvent) => void
}) {
    // Determine card style based on scope
    const isGlobal = collection.scope === "global";

    return (
        <Link
            href={`/library/${collection.id}`}
            className={`
                group relative block p-6 rounded-xl border transition-all duration-300
                ${isGlobal
                    ? "bg-gradient-to-br from-[#1a1510] to-[#251e16] border-[var(--gold)]/30 hover:border-[var(--gold)]/60"
                    : "bg-[#0d0a07] border-[var(--border-ornate)] hover:border-[var(--gold)]/40 hover:bg-[#1a1510]/50"
                }
            `}
        >
            {/* Header */}
            <div className="flex justify-between items-start mb-3">
                <div className="flex items-center gap-2">
                    {isGlobal ? (
                        <span className="px-2 py-0.5 text-[10px] uppercase tracking-wider bg-[var(--gold)]/10 text-[var(--gold)] rounded border border-[var(--gold)]/20">
                            Global
                        </span>
                    ) : (
                        <span className="px-2 py-0.5 text-[10px] uppercase tracking-wider bg-[var(--parchment)]/10 text-[var(--parchment)] rounded border border-[var(--parchment)]/20">
                            Private
                        </span>
                    )}
                </div>

                <div className="flex items-center gap-2">
                    {/* Toggle Switch */}
                    <button
                        onClick={(e) => {
                            e.preventDefault();
                            onToggle(collection.id, collection.is_enabled);
                        }}
                        className={`
                            relative inline-flex h-5 w-9 items-center rounded-full transition-colors focus:outline-none
                            ${collection.is_enabled ? 'bg-[var(--gold)]' : 'bg-[var(--parchment-dark)]/30'}
                        `}
                        title={collection.is_enabled ? "Disable Collection" : "Enable Collection"}
                    >
                        <span
                            className={`
                                inline-block h-3 w-3 transform rounded-full bg-white transition-transform
                                ${collection.is_enabled ? 'translate-x-5' : 'translate-x-1'}
                            `}
                        />
                    </button>

                    {/* Delete (only private) */}
                    {!isGlobal && onDelete && (
                        <button
                            onClick={(e) => onDelete(collection.id, e)}
                            className="text-[var(--parchment-dark)] hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity ml-2"
                        >
                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                            </svg>
                        </button>
                    )}
                </div>
            </div>

            <h3 className="text-xl font-bold text-[var(--parchment)] group-hover:text-[var(--gold)] transition-colors mb-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                {collection.name}
            </h3>

            <p className="text-sm text-[var(--parchment-mid)] line-clamp-2 h-10 mb-4">
                {collection.description || "No description provided."}
            </p>

            {/* Footer - only show for private collections */}
            {!isGlobal && (
                <div className="flex items-center gap-4 text-xs text-[var(--parchment-mid)]/70">
                    <div className="flex items-center gap-1">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                        </svg>
                        <span>{collection.document_count} Documents</span>
                    </div>
                    {collection.created_at && (
                        <span>• Created {new Date(collection.created_at).toLocaleDateString()}</span>
                    )}
                </div>
            )}
        </Link>
    );
}
