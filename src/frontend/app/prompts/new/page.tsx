"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { authFetch } from "@/lib/auth";
import { API_URL } from "@/lib/types";


export default function NewPromptPage() {
    const router = useRouter();
    const [title, setTitle] = useState("");
    const [content, setContent] = useState("");
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!title.trim() || !content.trim()) return;

        setSaving(true);
        setError(null);

        try {
            const res = await authFetch(`${API_URL}/prompts`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({ title, content }),
            });

            if (!res.ok) throw new Error("Failed to create prompt");

            router.push("/prompts");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to save");
        } finally {
            setSaving(false);
        }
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

            <div className="relative z-10 max-w-3xl mx-auto">
                {/* Back link */}
                <Link
                    href="/prompts"
                    className="inline-flex items-center gap-2 text-[var(--parchment-dark)] hover:text-[var(--gold)] transition-colors mb-6"
                >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
                    </svg>
                    Back to Prompts
                </Link>

                {/* Header */}
                <div className="mb-8">
                    <h1
                        className="text-3xl text-[var(--gold)]"
                        style={{ fontFamily: "var(--font-cinzel), 'Cinzel', serif" }}
                    >
                        Create New Prompt
                    </h1>
                    <p className="text-[var(--parchment-dark)] mt-1" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                        Create a reusable prompt template for manuscript transcription
                    </p>
                </div>

                {/* Error */}
                {error && (
                    <div className="mb-6 p-4 rounded-lg bg-red-900/30 border border-red-700 text-red-200">
                        {error}
                    </div>
                )}

                {/* Form */}
                <form onSubmit={handleSubmit} className="space-y-6">
                    <div className="card-scholarly">
                        {/* Title Field */}
                        <div className="mb-6">
                            <label
                                htmlFor="title"
                                className="block mb-2 text-sm font-medium text-[var(--gold)]"
                                style={{ fontFamily: "var(--font-cinzel), serif" }}
                            >
                                Title
                            </label>
                            <input
                                id="title"
                                type="text"
                                value={title}
                                onChange={(e) => setTitle(e.target.value)}
                                placeholder="e.g., Latin Translation, Paleography Analysis"
                                required
                                className="w-full px-4 py-3 rounded-lg bg-[var(--ink)] border border-[var(--border-ornate)] text-[var(--text-light)] placeholder-[var(--parchment-dark)] focus:border-[var(--gold)] focus:outline-none focus:ring-2 focus:ring-[var(--gold)]/20 transition-all"
                                style={{ fontFamily: "var(--font-cormorant), serif", fontSize: "1.1rem" }}
                            />
                        </div>

                        {/* Content Field */}
                        <div>
                            <label
                                htmlFor="content"
                                className="block mb-2 text-sm font-medium text-[var(--gold)]"
                                style={{ fontFamily: "var(--font-cinzel), serif" }}
                            >
                                Prompt Content
                            </label>
                            <textarea
                                id="content"
                                value={content}
                                onChange={(e) => setContent(e.target.value)}
                                placeholder="Enter your prompt template here...

Example: Translate the following medieval Latin manuscript text into modern English. Provide historical context where relevant and note any uncertain readings."
                                required
                                rows={12}
                                className="w-full px-4 py-3 rounded-lg bg-[var(--ink)] border border-[var(--border-ornate)] text-[var(--text-light)] placeholder-[var(--parchment-dark)] focus:border-[var(--gold)] focus:outline-none focus:ring-2 focus:ring-[var(--gold)]/20 transition-all resize-y min-h-[200px]"
                                style={{ fontFamily: "var(--font-cormorant), serif", fontSize: "1.1rem" }}
                            />
                        </div>
                    </div>

                    {/* Buttons */}
                    <div className="flex gap-4">
                        <Link
                            href="/prompts"
                            className="flex-1 px-6 py-3 rounded-lg text-center border border-[var(--border-ornate)] text-[var(--parchment)] hover:border-[var(--gold)] hover:text-[var(--gold)] transition-all"
                            style={{ fontFamily: "var(--font-cinzel), serif" }}
                        >
                            Cancel
                        </Link>
                        <button
                            type="submit"
                            disabled={saving || !title.trim() || !content.trim()}
                            className="flex-1 px-6 py-3 rounded-lg bg-gradient-to-r from-[var(--gold)] to-[var(--parchment-dark)] text-[var(--ink)] font-semibold hover:shadow-lg hover:shadow-[var(--gold)]/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                            style={{ fontFamily: "var(--font-cinzel), serif" }}
                        >
                            {saving ? "Creating..." : "Create Prompt"}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}
