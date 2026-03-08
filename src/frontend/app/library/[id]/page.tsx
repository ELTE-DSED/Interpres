"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { authFetch } from "@/lib/auth";
import { API_URL } from "@/lib/types";
import PageHeader from "@/components/PageHeader";

interface Collection {
    id: string;
    name: string;
    description: string | null;
    scope: "global" | "private";
    user_id: string | null;
}

interface Document {
    id: string;
    filename: string;
    file_type: string;
    status: string;
    chunk_count: number;
    error_message: string | null;
    created_at: string;
}


export default function CollectionDetailPage() {
    const params = useParams();
    const id = params.id as string;

    const [collection, setCollection] = useState<Collection | null>(null);
    const [documents, setDocuments] = useState<Document[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);

    // Upload state
    const [isUploading, setIsUploading] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const fetchData = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            // Fetch Collection Info
            const resCol = await authFetch(`${API_URL}/api/collections/${id}`);
            if (!resCol.ok) {
                if (resCol.status === 401) throw new Error("Please sign in to view this collection");
                if (resCol.status === 404) throw new Error("Collection not found");
                if (resCol.status === 403) throw new Error("Access denied");
                throw new Error("Failed to load collection");
            }
            const colData = await resCol.json();
            setCollection(colData);

            // Fetch Documents
            const resDocs = await authFetch(`${API_URL}/api/collections/${id}/documents`);
            if (resDocs.ok) {
                const docsData = await resDocs.json();
                setDocuments(docsData);
            }
        } catch (err) {
            setError(err instanceof Error ? err.message : "Error loading data");
        } finally {
            setLoading(false);
        }
    }, [id]);

    useEffect(() => {
        if (id) fetchData();
    }, [id, fetchData]);

    // Poll for status updates if any pending
    useEffect(() => {
        if (documents.some(d => d.status === "pending" || d.status === "processing")) {
            const interval = setInterval(() => {
                // Silent refresh of docs
                authFetch(`${API_URL}/api/collections/${id}/documents`)
                    .then(r => r.json())
                    .then(d => setDocuments(d))
                    .catch(() => { });
            }, 3000);
            return () => clearInterval(interval);
        }
    }, [documents, id]);

    const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;

        setIsUploading(true);
        try {
            const formData = new FormData();
            formData.append("file", file);

            const res = await authFetch(`${API_URL}/api/collections/${id}/documents`, {
                method: "POST",
                body: formData
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "Upload failed");
            }

            // Refresh list
            const resDocs = await authFetch(`${API_URL}/api/collections/${id}/documents`);
            if (resDocs.ok) {
                const docsData = await resDocs.json();
                setDocuments(docsData);
            }

            // Clear input
            if (fileInputRef.current) fileInputRef.current.value = "";
            toast.success("Document uploaded successfully");

        } catch (err) {
            toast.error(err instanceof Error ? err.message : "Upload failed");
        } finally {
            setIsUploading(false);
        }
    };

    const handleDeleteDoc = (docId: string) => {
        toast("Remove this document?", {
            action: {
                label: "Delete",
                onClick: async () => {
                    try {
                        await authFetch(`${API_URL}/api/collections/${id}/documents/${docId}`, {
                            method: "DELETE",
                        });
                        setDocuments(docs => docs.filter(d => d.id !== docId));
                        toast.success("Document removed");
                    } catch {
                        toast.error("Failed to delete document");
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

    const handleSignIn = () => {
        window.location.href = `${API_URL}/auth/login`;
    };

    if (loading) {
        return (
            <div className="flex items-center justify-center h-screen bg-[#0d0a07]">
                <div className="w-12 h-12 border-2 border-[var(--gold)]/30 border-t-[var(--gold)] rounded-full animate-spin" />
            </div>
        );
    }

    if (error || !collection) {
        return (
            <div className="max-w-7xl mx-auto p-6 md:p-8 text-center flex flex-col items-center gap-6">
                <h2 className="text-[var(--burgundy)] text-xl mb-4">{error || "Not found"}</h2>
                {error?.includes("sign in") ? (
                    <button
                        onClick={handleSignIn}
                        className="flex items-center gap-2 px-6 py-3 bg-[var(--gold)]/10 border border-[var(--gold)] rounded-lg text-[var(--gold)] hover:bg-[var(--gold)]/20 transition-all font-semibold"
                        style={{ fontFamily: "var(--font-cinzel), serif" }}
                    >
                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3 3V7a3 3 0 013-3h7a3 3 0 013 3v1" />
                        </svg>
                        <span>Sign In</span>
                    </button>
                ) : (
                    <Link href="/library" className="text-[var(--gold)] hover:underline">← Back to Library</Link>
                )}
            </div>
        );
    }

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
                <div className="flex items-center justify-between mb-2">
                    <PageHeader title="BIBLIOTHECA" />
                </div>

                {/* Breadcrumb */}
                <div className="flex items-center gap-2 text-sm text-[var(--parchment-dark)] mb-6">
                    <Link href="/library" className="hover:text-[var(--gold)] transition-colors">Library</Link>
                    <span>/</span>
                    <span className="text-[var(--parchment)]">{collection.name}</span>
                </div>

                {/* Header */}
                <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-6 mb-10 pb-6 border-b border-[var(--border-ornate)]">
                    <div>
                        <div className="flex items-center gap-3 mb-2">
                            <h1 className="text-3xl text-[var(--gold)]" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                {collection.name}
                            </h1>
                            {collection.scope === "global" && (
                                <span className="px-2 py-0.5 text-[10px] uppercase tracking-wider bg-[var(--gold)]/10 text-[var(--gold)] rounded border border-[var(--gold)]/20">
                                    Global
                                </span>
                            )}
                        </div>
                        <p className="text-[var(--parchment)] max-w-2xl">
                            {collection.description}
                        </p>
                    </div>

                    {collection.scope !== "global" && (
                        <div className="flex items-center gap-3">
                            <input
                                type="file"
                                ref={fileInputRef}
                                onChange={handleUpload}
                                accept=".pdf,.txt,.md"
                                className="hidden"
                            />
                            <button
                                onClick={() => fileInputRef.current?.click()}
                                disabled={isUploading}
                                className="flex items-center gap-2 px-6 py-3 bg-[var(--gold)] text-[#0d0a07] font-semibold rounded hover:bg-[var(--gold-light)] transition-colors disabled:opacity-50"
                            >
                                {isUploading ? (
                                    <div className="w-4 h-4 border-2 border-[#0d0a07]/30 border-t-[#0d0a07] rounded-full animate-spin" />
                                ) : (
                                    <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
                                    </svg>
                                )}
                                <span className="whitespace-nowrap">Upload Document</span>
                            </button>
                        </div>
                    )}
                </div>

                {/* Documents List - only for private collections */}
                {collection.scope === "global" ? (
                    <div className="p-8 rounded-xl border border-[var(--border-ornate)] bg-[#1a1510]/50 text-center">
                        <p className="text-[var(--parchment-mid)] text-sm italic" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                            This is a built-in collection managed by the system. Its data is stored in the vector database and cannot be modified.
                        </p>
                    </div>
                ) : (
                    <div className="bg-[#1a1510]/50 rounded-xl border border-[var(--border-ornate)] overflow-hidden">
                        <table className="w-full text-left">
                            <thead className="bg-[#0d0a07] text-[var(--parchment-dark)] text-sm uppercase tracking-wider border-b border-[var(--border-ornate)]">
                                <tr>
                                    <th className="p-4 font-medium w-1/3">Document Name</th>
                                    <th className="p-4 font-medium">Type</th>
                                    <th className="p-4 font-medium">Status</th>
                                    <th className="p-4 font-medium">Chunks</th>
                                    <th className="p-4 font-medium">Date</th>
                                    <th className="p-4 font-medium text-right">Actions</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-[var(--border-ornate)]">
                                {documents.length === 0 ? (
                                    <tr>
                                        <td colSpan={6} className="p-8 text-center text-[var(--parchment-dark)]">
                                            No documents found in this collection.
                                        </td>
                                    </tr>
                                ) : (
                                    documents.map(doc => (
                                        <tr key={doc.id} className="hover:bg-[var(--deep-brown)]/30 transition-colors group">
                                            <td className="p-4 text-[var(--parchment)] font-medium">
                                                <div className="flex items-center gap-2">
                                                    <svg className="w-4 h-4 text-[var(--gold)]/70" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                                    </svg>
                                                    {doc.filename}
                                                </div>
                                                {doc.error_message && (
                                                    <p className="text-[10px] text-red-400 mt-1">{doc.error_message}</p>
                                                )}
                                            </td>
                                            <td className="p-4 text-[var(--parchment-dark)] uppercase text-xs">{doc.file_type}</td>
                                            <td className="p-4">
                                                <StatusBadge status={doc.status} />
                                            </td>
                                            <td className="p-4 text-[var(--parchment-dark)]">{doc.chunk_count > 0 ? doc.chunk_count : "-"}</td>
                                            <td className="p-4 text-[var(--parchment-dark)] text-sm">{new Date(doc.created_at).toLocaleDateString()}</td>
                                            <td className="p-4 text-right">
                                                <button
                                                    onClick={() => handleDeleteDoc(doc.id)}
                                                    className="text-[var(--parchment-dark)] hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"
                                                    title="Delete Document"
                                                >
                                                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                                    </svg>
                                                </button>
                                            </td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}

function StatusBadge({ status }: { status: string }) {
    if (status === "complete") {
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-900/30 text-green-400 border border-green-800/30">Ready</span>;
    }
    if (status === "processing") {
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-900/30 text-blue-400 border border-blue-800/30 animate-pulse">Processing</span>;
    }
    if (status === "failed") {
        return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-900/30 text-red-400 border border-red-800/30">Failed</span>;
    }
    return <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-800 text-gray-400 border border-gray-700">Pending</span>;
}
