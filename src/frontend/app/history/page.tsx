"use client";

import { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import ManuscriptCard from "@/components/ManuscriptCard";
import TranslationModal from "@/components/TranslationModal";
import { API_URL } from "@/lib/types";

interface Translation {
    id: number;
    image_name: string | null;
    image_path: string | null;
    ocr_model: string | null;
    correction_model: string | null;
    rag_model: string | null;
    llm_model: string | null;
    ocr_text: string | null;
    corrected_text: string | null;
    rag_context: string[];
    llm_response: string | null;
    prompt: string | null;
    final_prompt: string | null;
    note: string | null;
    created_at: string;
    is_shared: boolean;
    share_id: string | null;
}

interface TranslationsResponse {
    translations: Translation[];
    total: number;
    limit: number;
    offset: number;
}


export default function HistoryPage() {
    const [translations, setTranslations] = useState<Translation[]>([]);
    const [total, setTotal] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [selectedTranslation, setSelectedTranslation] = useState<Translation | null>(null);
    const [page, setPage] = useState(0);
    const limit = 12; // Grid of 12

    const handleLogin = () => {
        window.location.href = `${API_URL}/auth/login`;
    };

    const fetchTranslations = useCallback(async () => {
        setLoading(true);
        setError(null);

        try {
            const res = await fetch(
                `${API_URL}/translations?limit=${limit}&offset=${page * limit}`,
                {
                    credentials: "include",
                }
            );

            if (res.status === 401) {
                setError("Please log in to view your translation history");
                return;
            }

            if (!res.ok) {
                throw new Error("Failed to fetch translations");
            }

            const data: TranslationsResponse = await res.json();
            setTranslations(data.translations);
            setTotal(data.total);
        } catch (err) {
            setError(err instanceof Error ? err.message : "An error occurred");
        } finally {
            setLoading(false);
        }
    }, [page]);

    useEffect(() => {
        fetchTranslations();
    }, [fetchTranslations]);

    const handleDelete = (id: number) => {
        toast("Delete this manuscript?", {
            description: "This action cannot be undone.",
            action: {
                label: "Delete",
                onClick: async () => {
                    try {
                        await fetch(`${API_URL}/translations/${id}`, {
                            method: "DELETE",
                            credentials: "include",
                        });
                        fetchTranslations();
                        toast.success("Manuscript deleted");
                    } catch (err) {
                        toast.error("Delete failed");
                        console.error("Delete failed:", err);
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

    const handleToggleShare = async (id: number, currentlyShared: boolean) => {
        try {
            const endpoint = currentlyShared ? 'unshare' : 'share';
            const res = await fetch(`${API_URL}/translations/${id}/${endpoint}`, {
                method: "POST",
                credentials: "include",
            });

            if (!res.ok) throw new Error("Failed to toggle share status");

            const data = await res.json();

            // Optimistically update the translation in the list
            setTranslations(prev => prev.map(t => {
                if (t.id === id) {
                    return {
                        ...t,
                        is_shared: !currentlyShared,
                        share_id: currentlyShared ? null : data.share_id
                    };
                }
                return t;
            }));

            if (!currentlyShared) {
                toast.success("Translation is now public", {
                    description: "You can copy the link from the card."
                });
            } else {
                toast.success("Translation is private again");
            }
        } catch (err) {
            toast.error("Failed to update sharing status");
            console.error(err);
        }
    };

    const handleExpand = (id: number) => {
        const translation = translations.find((t) => t.id === id);
        setSelectedTranslation(translation || null);
    };

    const totalPages = Math.ceil(total / limit);

    return (
        <div className="max-w-7xl mx-auto p-6 md:p-8">
            {/* Header */}
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1
                        className="text-3xl text-[var(--gold)]"
                        style={{ fontFamily: "var(--font-cinzel), 'Cinzel', serif" }}
                    >
                        The Archives
                    </h1>
                    <p className="text-[var(--parchment-dark)] mt-1" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                        {total} manuscript{total !== 1 ? "s" : ""} in your collection
                    </p>
                </div>

                {/* Decorative flourish */}
                <div className="hidden md:flex items-center gap-2 text-[var(--gold)]/40">
                    <span className="w-12 h-px bg-gradient-to-r from-transparent to-[var(--gold)]/50"></span>
                    <span className="text-2xl">❦</span>
                    <span className="w-12 h-px bg-gradient-to-l from-transparent to-[var(--gold)]/50"></span>
                </div>
            </div>

            {/* Loading state */}
            {loading && (
                <div className="flex items-center justify-center py-20">
                    <div className="w-12 h-12 border-2 border-[var(--gold)]/30 border-t-[var(--gold)] rounded-full animate-spin" />
                </div>
            )}

            {/* Error state */}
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

            {/* Empty state */}
            {!loading && !error && translations.length === 0 && (
                <div className="text-center py-20">
                    <div className="w-24 h-24 mx-auto mb-6 rounded-full bg-[var(--deep-brown)] flex items-center justify-center">
                        <svg className="w-12 h-12 text-[var(--parchment-dark)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
                        </svg>
                    </div>
                    <h3 className="text-xl text-[var(--gold)] mb-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                        Your archives are empty
                    </h3>
                    <p className="text-[var(--parchment-dark)]" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                        Begin transcribing manuscripts to build your collection
                    </p>
                </div>
            )}

            {/* Grid of manuscripts */}
            {!loading && !error && translations.length > 0 && (
                <>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                        {translations.map((t) => (
                            <ManuscriptCard
                                key={t.id}
                                id={t.id}
                                imageName={t.image_name}
                                imagePath={t.image_path}
                                ocrModel={t.ocr_model}
                                llmModel={t.llm_model}
                                llmResponse={t.llm_response}
                                createdAt={t.created_at}
                                isShared={t.is_shared}
                                shareId={t.share_id}
                                onExpand={handleExpand}
                                onDelete={handleDelete}
                                onToggleShare={handleToggleShare}
                            />
                        ))}
                    </div>

                    {/* Pagination */}
                    {totalPages > 1 && (
                        <div className="flex items-center justify-center gap-4 mt-10">
                            <button
                                onClick={() => setPage((p) => Math.max(0, p - 1))}
                                disabled={page === 0}
                                className="px-4 py-2 rounded-lg border border-[var(--border-ornate)] text-[var(--parchment)] disabled:opacity-30 hover:border-[var(--gold)] hover:text-[var(--gold)] transition-colors"
                            >
                                ← Previous
                            </button>
                            <span className="text-[var(--parchment-dark)]">
                                Page {page + 1} of {totalPages}
                            </span>
                            <button
                                onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                                disabled={page >= totalPages - 1}
                                className="px-4 py-2 rounded-lg border border-[var(--border-ornate)] text-[var(--parchment)] disabled:opacity-30 hover:border-[var(--gold)] hover:text-[var(--gold)] transition-colors"
                            >
                                Next →
                            </button>
                        </div>
                    )}
                </>
            )}

            {/* Translation Modal */}
            <TranslationModal
                translation={selectedTranslation}
                onClose={() => setSelectedTranslation(null)}
            />
        </div>
    );
}
