"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";

interface Translation {
    id: number;
    image_name: string | null;
    image_path: string | null;
    ocr_model: string | null;
    correction_model: string | null;
    llm_model: string | null;
    ocr_text: string | null;
    corrected_text: string | null;
    rag_context: string[];
    llm_response: string | null;
    prompt: string | null;
    final_prompt: string | null;  // Complete prompt with RAG context
    created_at: string;
}

interface TranslationsResponse {
    translations: Translation[];
    total: number;
    limit: number;
    offset: number;
}

const API_URL = "http://localhost:8001";

export default function HistoryPage() {
    const [translations, setTranslations] = useState<Translation[]>([]);
    const [total, setTotal] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [expandedId, setExpandedId] = useState<number | null>(null);
    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null);
    const [deleteAllConfirm, setDeleteAllConfirm] = useState(false);
    const [page, setPage] = useState(0);
    const limit = 10;

    const fetchTranslations = useCallback(async () => {
        setLoading(true);
        setError(null);

        try {
            const token = localStorage.getItem("auth_token");
            if (!token) {
                setError("Please log in to view your translation history");
                setLoading(false);
                return;
            }

            const res = await fetch(
                `${API_URL}/translations?limit=${limit}&offset=${page * limit}`,
                {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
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
        // Check for token in URL (from OAuth callback)
        const urlParams = new URLSearchParams(window.location.search);
        const urlToken = urlParams.get("token");

        if (urlToken) {
            localStorage.setItem("auth_token", urlToken);
            // Clean URL
            window.history.replaceState({}, "", "/history");
            // Force fetch immediately with new token
            fetchTranslations();
        } else {
            // Normal fetch from localStorage
            fetchTranslations();
        }
    }, [fetchTranslations]);

    /* Removed duplicate fetchTranslations call */

    const handleDelete = async (id: number) => {
        try {
            const token = localStorage.getItem("auth_token");
            const res = await fetch(`${API_URL}/translations/${id}`, {
                method: "DELETE",
                headers: {
                    Authorization: `Bearer ${token}`,
                },
            });

            if (res.ok) {
                setTranslations((prev) => prev.filter((t) => t.id !== id));
                setTotal((prev) => prev - 1);
            }
        } catch (err) {
            console.error("Failed to delete translation:", err);
        } finally {
            setDeleteConfirmId(null);
        }
    };

    const handleDeleteAll = async () => {
        try {
            const token = localStorage.getItem("auth_token");
            const res = await fetch(`${API_URL}/translations`, {
                method: "DELETE",
                headers: {
                    Authorization: `Bearer ${token}`,
                },
            });

            if (res.ok) {
                setTranslations([]);
                setTotal(0);
                setPage(0);
            }
        } catch (err) {
            console.error("Failed to delete all translations:", err);
        } finally {
            setDeleteAllConfirm(false);
        }
    };

    const formatDate = (dateStr: string) => {
        try {
            return new Date(dateStr).toLocaleDateString("en-US", {
                year: "numeric",
                month: "short",
                day: "numeric",
                hour: "2-digit",
                minute: "2-digit",
            });
        } catch {
            return dateStr;
        }
    };

    const truncateText = (text: string | null, maxLength = 150) => {
        if (!text) return "";
        return text.length > maxLength ? text.slice(0, maxLength) + "..." : text;
    };

    const totalPages = Math.ceil(total / limit);

    return (
        <div
            className="min-h-screen p-6 md:p-8"
            style={{
                background: `
          linear-gradient(180deg, rgba(26, 21, 16, 0.95) 0%, rgba(26, 21, 16, 0.85) 50%, rgba(26, 21, 16, 0.95) 100%),
          url('/medieval-bg.png')
        `,
                backgroundSize: "cover",
                backgroundPosition: "center",
                backgroundAttachment: "fixed",
            }}
        >
            {/* Header */}
            <div className="max-w-4xl mx-auto mb-8">
                <div className="flex items-center justify-between">
                    <h1
                        className="text-3xl md:text-4xl font-bold"
                        style={{
                            color: "#c9a227",
                            fontFamily: "Cinzel, serif",
                            textShadow: "0 2px 4px rgba(0,0,0,0.5)",
                        }}
                    >
                        Translation History
                    </h1>
                    <div className="flex items-center gap-3">
                        {total > 0 && (
                            <button
                                onClick={() => setDeleteAllConfirm(true)}
                                className="px-4 py-2 rounded-lg text-sm font-medium transition-all duration-300 hover:scale-105"
                                style={{
                                    background: "rgba(139, 68, 68, 0.3)",
                                    color: "#cf6679",
                                    fontFamily: "Cinzel, serif",
                                    border: "1px solid rgba(139, 68, 68, 0.5)",
                                }}
                            >
                                Delete All
                            </button>
                        )}
                        <Link
                            href="/"
                            className="px-4 py-2 rounded-lg text-sm font-medium transition-all duration-300 hover:scale-105"
                            style={{
                                background: "linear-gradient(135deg, #c9a227 0%, #8b6914 100%)",
                                color: "#1a1510",
                                fontFamily: "Cinzel, serif",
                            }}
                        >
                            ← Back to Translator
                        </Link>
                    </div>
                </div>
                {total > 0 && (
                    <p
                        className="mt-2 text-sm"
                        style={{ color: "#8b7355", fontFamily: "Cormorant Garamond, serif" }}
                    >
                        {total} translation{total !== 1 ? "s" : ""} in your history
                    </p>
                )}
            </div>

            {/* Content */}
            <div className="max-w-4xl mx-auto">
                {loading ? (
                    <div className="text-center py-12">
                        <div
                            className="inline-block w-8 h-8 border-2 rounded-full animate-spin"
                            style={{ borderColor: "#c9a227", borderTopColor: "transparent" }}
                        />
                        <p className="mt-4" style={{ color: "#8b7355" }}>
                            Loading translations...
                        </p>
                    </div>
                ) : error ? (
                    <div
                        className="text-center py-12 rounded-xl mx-auto max-w-md"
                        style={{ background: "rgba(61, 41, 20, 0.8)", border: "1px solid rgba(201, 162, 39, 0.3)" }}
                    >
                        <h2 className="text-xl mb-4" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                            {error.includes("log in") ? "🔒 Authentication Required" : "⚠️ Error"}
                        </h2>
                        <p className="mb-4 px-4" style={{ color: "#d4c5a9", fontFamily: 'Cormorant Garamond, serif' }}>
                            {error}
                        </p>
                        <Link
                            href="/"
                            className="inline-block px-6 py-2 rounded"
                            style={{
                                background: "linear-gradient(135deg, #722f37 0%, #8b3a42 100%)",
                                color: "#f5f0e6",
                                fontFamily: "Cinzel, serif",
                            }}
                        >
                            ← Return to Main Page
                        </Link>
                    </div>
                ) : translations.length === 0 ? (
                    <div
                        className="text-center py-12 rounded-xl"
                        style={{ background: "rgba(26, 21, 16, 0.8)" }}
                    >
                        <p style={{ color: "#8b7355", fontFamily: "Cormorant Garamond, serif" }}>
                            No translations yet. Start translating to build your history!
                        </p>
                        <Link
                            href="/"
                            className="mt-4 inline-block px-6 py-3 rounded-lg font-medium transition-all duration-300 hover:scale-105"
                            style={{
                                background: "linear-gradient(135deg, #c9a227 0%, #8b6914 100%)",
                                color: "#1a1510",
                                fontFamily: "Cinzel, serif",
                            }}
                        >
                            Start Translating
                        </Link>
                    </div>
                ) : (
                    <>
                        {/* Translation Cards */}
                        <div className="space-y-4">
                            {translations.map((t) => (
                                <div
                                    key={t.id}
                                    className="rounded-xl overflow-hidden transition-all duration-300"
                                    style={{
                                        background: "rgba(26, 21, 16, 0.9)",
                                        border: "1px solid rgba(201, 162, 39, 0.3)",
                                        boxShadow: "0 4px 20px rgba(0, 0, 0, 0.4)",
                                    }}
                                >
                                    {/* Card Header */}
                                    <div
                                        className="p-4 cursor-pointer flex items-center justify-between"
                                        onClick={() => setExpandedId(expandedId === t.id ? null : t.id)}
                                        style={{ borderBottom: expandedId === t.id ? "1px solid rgba(201, 162, 39, 0.2)" : "none" }}
                                    >
                                        <div className="flex-1">
                                            <div className="flex items-center gap-3 mb-2">
                                                <span
                                                    className="text-sm font-medium"
                                                    style={{ color: "#c9a227", fontFamily: "Cinzel, serif" }}
                                                >
                                                    {t.image_name || "Untitled"}
                                                </span>
                                                <span
                                                    className="text-xs px-2 py-0.5 rounded"
                                                    style={{ background: "rgba(201, 162, 39, 0.2)", color: "#c9a227" }}
                                                >
                                                    {t.ocr_model}
                                                </span>
                                            </div>
                                            <p
                                                className="text-sm"
                                                style={{ color: "#a69070", fontFamily: "Cormorant Garamond, serif" }}
                                            >
                                                {truncateText(t.llm_response)}
                                            </p>
                                            <p
                                                className="text-xs mt-2"
                                                style={{ color: "#6b5a45" }}
                                            >
                                                {formatDate(t.created_at)}
                                            </p>
                                        </div>
                                        <div className="flex items-center gap-2 ml-4">
                                            <button
                                                onClick={(e) => {
                                                    e.stopPropagation();
                                                    e.preventDefault();
                                                    setDeleteConfirmId(t.id);
                                                }}
                                                className="p-2 rounded-lg transition-colors hover:bg-red-900/30"
                                                style={{ color: "#8b4444" }}
                                                title="Delete"
                                            >
                                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                                </svg>
                                            </button>
                                            <svg
                                                className={`w-5 h-5 transition-transform ${expandedId === t.id ? "rotate-180" : ""}`}
                                                style={{ color: "#c9a227" }}
                                                fill="none"
                                                stroke="currentColor"
                                                viewBox="0 0 24 24"
                                            >
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 9l-7 7-7-7" />
                                            </svg>
                                        </div>
                                    </div>

                                    {/* Expanded Content */}
                                    {expandedId === t.id && (
                                        <div className="p-4 space-y-4">
                                            {/* Uploaded Image */}
                                            {t.image_path && (
                                                <div>
                                                    <h4 className="text-xs font-medium mb-2" style={{ color: "#8b7355", fontFamily: "Cinzel, serif" }}>
                                                        Uploaded Image
                                                    </h4>
                                                    <div className="rounded-lg overflow-hidden" style={{ background: "rgba(0,0,0,0.3)", padding: "8px" }}>
                                                        <img
                                                            src={`${API_URL}/uploads/${t.image_path}`}
                                                            alt={t.image_name || "Uploaded image"}
                                                            className="max-w-full h-auto rounded-lg"
                                                            style={{ maxHeight: "400px", objectFit: "contain" }}
                                                        />
                                                    </div>
                                                </div>
                                            )}

                                            {/* Prompt */}
                                            {t.prompt && (
                                                <div>
                                                    <h4 className="text-xs font-medium mb-1" style={{ color: "#8b7355", fontFamily: "Cinzel, serif" }}>
                                                        Prompt
                                                    </h4>
                                                    <p className="text-sm p-3 rounded-lg whitespace-pre-wrap" style={{ background: "rgba(0,0,0,0.3)", color: "#a69070", fontFamily: "Cormorant Garamond, serif" }}>
                                                        {t.prompt}
                                                    </p>
                                                </div>
                                            )}

                                            {/* OCR Text */}
                                            {t.ocr_text && (
                                                <div>
                                                    <h4 className="text-xs font-medium mb-1" style={{ color: "#8b7355", fontFamily: "Cinzel, serif" }}>
                                                        OCR Text
                                                    </h4>
                                                    <p className="text-sm p-3 rounded-lg whitespace-pre-wrap" style={{ background: "rgba(0,0,0,0.3)", color: "#a69070", fontFamily: "Cormorant Garamond, serif" }}>
                                                        {t.ocr_text}
                                                    </p>
                                                </div>
                                            )}

                                            {/* Corrected Text */}
                                            {t.corrected_text && t.corrected_text !== t.ocr_text && (
                                                <div>
                                                    <h4 className="text-xs font-medium mb-1" style={{ color: "#8b7355", fontFamily: "Cinzel, serif" }}>
                                                        Corrected Text
                                                    </h4>
                                                    <p className="text-sm p-3 rounded-lg whitespace-pre-wrap" style={{ background: "rgba(0,0,0,0.3)", color: "#a69070", fontFamily: "Cormorant Garamond, serif" }}>
                                                        {t.corrected_text}
                                                    </p>
                                                </div>
                                            )}

                                            {/* LLM Response */}
                                            {t.llm_response && (
                                                <div>
                                                    <h4 className="text-xs font-medium mb-1" style={{ color: "#8b7355", fontFamily: "Cinzel, serif" }}>
                                                        Translation
                                                    </h4>
                                                    <p className="text-sm p-3 rounded-lg whitespace-pre-wrap" style={{ background: "rgba(0,0,0,0.3)", color: "#f5f0e6", fontFamily: "Cormorant Garamond, serif" }}>
                                                        {t.llm_response}
                                                    </p>
                                                </div>
                                            )}

                                            {/* Models Used */}
                                            <div className="flex flex-wrap gap-2 pt-2" style={{ borderTop: "1px solid rgba(201, 162, 39, 0.1)" }}>
                                                <span className="text-xs px-2 py-1 rounded" style={{ background: "rgba(201, 162, 39, 0.1)", color: "#8b7355" }}>
                                                    OCR: {t.ocr_model}
                                                </span>
                                                <span className="text-xs px-2 py-1 rounded" style={{ background: "rgba(201, 162, 39, 0.1)", color: "#8b7355" }}>
                                                    Correction: {t.correction_model}
                                                </span>
                                                <span className="text-xs px-2 py-1 rounded" style={{ background: "rgba(201, 162, 39, 0.1)", color: "#8b7355" }}>
                                                    LLM: {t.llm_model}
                                                </span>
                                            </div>
                                        </div>
                                    )}
                                </div>
                            ))}
                        </div>

                        {/* Pagination */}
                        {totalPages > 1 && (
                            <div className="flex justify-center items-center gap-4 mt-8">
                                <button
                                    onClick={() => setPage((p) => Math.max(0, p - 1))}
                                    disabled={page === 0}
                                    className="px-4 py-2 rounded-lg text-sm transition-colors disabled:opacity-50"
                                    style={{
                                        background: "rgba(201, 162, 39, 0.2)",
                                        color: "#c9a227",
                                        border: "1px solid rgba(201, 162, 39, 0.3)",
                                    }}
                                >
                                    Previous
                                </button>
                                <span style={{ color: "#8b7355" }}>
                                    Page {page + 1} of {totalPages}
                                </span>
                                <button
                                    onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                                    disabled={page >= totalPages - 1}
                                    className="px-4 py-2 rounded-lg text-sm transition-colors disabled:opacity-50"
                                    style={{
                                        background: "rgba(201, 162, 39, 0.2)",
                                        color: "#c9a227",
                                        border: "1px solid rgba(201, 162, 39, 0.3)",
                                    }}
                                >
                                    Next
                                </button>
                            </div>
                        )}
                    </>
                )}
            </div>

            {/* Delete Confirmation Modal */}
            {deleteConfirmId && (
                <div
                    className="fixed inset-0 z-50 flex items-center justify-center"
                    style={{ background: "rgba(0, 0, 0, 0.7)" }}
                    onClick={() => setDeleteConfirmId(null)}
                >
                    <div
                        className="p-6 rounded-xl max-w-sm mx-4"
                        style={{
                            background: "rgba(26, 21, 16, 0.98)",
                            border: "2px solid rgba(201, 162, 39, 0.5)",
                            boxShadow: "0 10px 40px rgba(0, 0, 0, 0.5)",
                        }}
                        onClick={(e) => e.stopPropagation()}
                    >
                        <h3
                            className="text-lg font-bold mb-4"
                            style={{ color: "#c9a227", fontFamily: "Cinzel, serif" }}
                        >
                            Delete Translation?
                        </h3>
                        <p className="mb-6" style={{ color: "#a69070" }}>
                            This action cannot be undone.
                        </p>
                        <div className="flex gap-3 justify-end">
                            <button
                                onClick={() => setDeleteConfirmId(null)}
                                className="px-4 py-2 rounded-lg"
                                style={{
                                    background: "rgba(201, 162, 39, 0.2)",
                                    color: "#c9a227",
                                    border: "1px solid rgba(201, 162, 39, 0.3)",
                                }}
                            >
                                Cancel
                            </button>
                            <button
                                onClick={() => handleDelete(deleteConfirmId)}
                                className="px-4 py-2 rounded-lg"
                                style={{
                                    background: "rgba(139, 68, 68, 0.8)",
                                    color: "#fff",
                                    border: "1px solid rgba(139, 68, 68, 0.5)",
                                }}
                            >
                                Delete
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Delete All Confirmation Modal */}
            {deleteAllConfirm && (
                <div
                    className="fixed inset-0 z-50 flex items-center justify-center"
                    style={{ background: "rgba(0, 0, 0, 0.7)" }}
                    onClick={() => setDeleteAllConfirm(false)}
                >
                    <div
                        className="p-6 rounded-xl max-w-sm mx-4"
                        style={{
                            background: "rgba(26, 21, 16, 0.98)",
                            border: "2px solid rgba(139, 68, 68, 0.5)",
                            boxShadow: "0 10px 40px rgba(0, 0, 0, 0.5)",
                        }}
                        onClick={(e) => e.stopPropagation()}
                    >
                        <h3
                            className="text-lg font-bold mb-4"
                            style={{ color: "#cf6679", fontFamily: "Cinzel, serif" }}
                        >
                            Delete All History?
                        </h3>
                        <p className="mb-6" style={{ color: "#a69070" }}>
                            This will permanently delete all {total} translation{total !== 1 ? "s" : ""} and their images. This action cannot be undone.
                        </p>
                        <div className="flex gap-3 justify-end">
                            <button
                                onClick={() => setDeleteAllConfirm(false)}
                                className="px-4 py-2 rounded-lg"
                                style={{
                                    background: "rgba(201, 162, 39, 0.2)",
                                    color: "#c9a227",
                                    border: "1px solid rgba(201, 162, 39, 0.3)",
                                }}
                            >
                                Cancel
                            </button>
                            <button
                                onClick={handleDeleteAll}
                                className="px-4 py-2 rounded-lg"
                                style={{
                                    background: "rgba(139, 68, 68, 0.8)",
                                    color: "#fff",
                                    border: "1px solid rgba(139, 68, 68, 0.5)",
                                }}
                            >
                                Delete All
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
