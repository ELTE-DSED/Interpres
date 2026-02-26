"use client";

import { useEffect, useCallback } from "react";
import ReactMarkdown from "react-markdown";
import Link from "next/link";
import { API_URL } from "@/lib/types";

export interface Translation {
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
}

export interface TranslationModalProps {
    translation: Translation | null;
    onClose?: () => void;
    isModal?: boolean;
}

export function TranslationView({ translation, onClose, isModal = false }: TranslationModalProps) {
    if (!translation) return null;

    const formatDate = (dateStr: string) => {
        const date = new Date(dateStr);
        return new Intl.DateTimeFormat("en-US", {
            weekday: "long",
            month: "long",
            day: "numeric",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(date);
    };

    return (
        <div
            className={`relative w-full max-w-6xl overflow-hidden rounded-2xl bg-gradient-to-br from-[#2a2015] to-[#1a1510] border border-[var(--gold)]/30 ${isModal ? 'max-h-[90vh] shadow-2xl' : 'shadow-lg mt-8'}`}
            onClick={isModal ? (e) => e.stopPropagation() : undefined}
            role={isModal ? "dialog" : "article"}
            aria-label={isModal ? "Translation View" : undefined}
        >
            {/* Header */}
            <div className="flex flex-col md:flex-row md:items-center justify-between p-6 border-b border-[var(--border-ornate)] gap-4">
                <div>
                    <h2 className="text-2xl text-[var(--gold)]" style={{ fontFamily: "var(--font-cinzel), 'Cinzel', serif" }}>
                        {translation.image_name || "Manuscript Translation"}
                    </h2>
                    <p className="text-sm text-[var(--parchment-dark)] mt-1">
                        {formatDate(translation.created_at)}
                    </p>
                </div>

                {/* Model badges */}
                <div className="flex flex-wrap items-center gap-2">
                    {translation.ocr_model && (
                        <span className="px-3 py-1 text-[10px] uppercase font-bold tracking-wider rounded-full bg-orange-950/50 text-orange-200 border border-orange-500/30" title="OCR Model">
                            OCR: {translation.ocr_model}
                        </span>
                    )}
                    {translation.correction_model && translation.correction_model !== "skip" && (
                        <span className="px-3 py-1 text-[10px] uppercase font-bold tracking-wider rounded-full bg-teal-950/50 text-teal-200 border border-teal-500/30" title="Correction Model">
                            Fix: {translation.correction_model}
                        </span>
                    )}
                    {translation.rag_model && translation.rag_model !== "skip" && (
                        <span className="px-3 py-1 text-[10px] uppercase font-bold tracking-wider rounded-full bg-sky-950/50 text-sky-200 border border-sky-500/30" title="RAG Model">
                            RAG: {translation.rag_model}
                        </span>
                    )}
                    {translation.llm_model && (
                        <span className="px-3 py-1 text-[10px] uppercase font-bold tracking-wider rounded-full bg-gradient-to-r from-[#722f37]/90 to-[#8b3a42]/90 text-white border border-[#c9a227]/40" title="LLM Model">
                            LLM: {translation.llm_model}
                        </span>
                    )}
                    {isModal && onClose && (
                        <button
                            onClick={onClose}
                            className="p-2 ml-2 rounded-lg text-[var(--parchment-dark)] hover:text-[var(--gold)] hover:bg-[var(--deep-brown)] transition-colors"
                        >
                            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                            </svg>
                        </button>
                    )}
                </div>
            </div>

            {/* Content - Two column layout */}
            <div className={`flex flex-col lg:flex-row ${isModal ? 'max-h-[calc(90vh-100px)] overflow-hidden' : ''}`}>
                {/* Left: Image */}
                <div className="lg:w-1/2 p-6 border-b lg:border-b-0 lg:border-r border-[var(--border-ornate)] overflow-y-auto">
                    <div className="relative aspect-[3/4] rounded-xl overflow-hidden bg-[var(--deep-brown)]">
                        {translation.image_path ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                                src={`${API_URL}/uploads/${translation.image_path}`}
                                alt={translation.image_name || "Manuscript"}
                                className="w-full h-full object-contain"
                                style={{ filter: "sepia(10%)" }}
                            />
                        ) : (
                            <div className="h-full flex items-center justify-center">
                                <svg className="w-16 h-16 text-[var(--parchment-dark)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                                </svg>
                            </div>
                        )}
                    </div>

                    {/* OCR Text (collapsed by default) */}
                    {translation.ocr_text && (
                        <details className="mt-4">
                            <summary className="cursor-pointer text-[var(--gold)] text-sm hover:text-[var(--gold-light)]" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                Original OCR Text
                            </summary>
                            <div
                                className="mt-2 p-3 rounded-lg bg-[var(--ink)]/50 text-[var(--parchment)] text-sm overflow-y-auto"
                                style={{
                                    fontFamily: "var(--font-manuscript), serif",
                                    maxHeight: "300px"
                                }}
                            >
                                <pre className="whitespace-pre-wrap">{translation.ocr_text}</pre>
                            </div>
                        </details>
                    )}
                    {/* Corrected Text (collapsed by default) */}
                    {translation.corrected_text && (
                        <details className="mt-4">
                            <summary className="cursor-pointer text-[var(--gold)] text-sm hover:text-[var(--gold-light)]" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                Corrected Text
                            </summary>
                            <div
                                className="mt-2 p-3 rounded-lg bg-[var(--ink)]/50 text-[var(--parchment)] text-sm overflow-y-auto border border-emerald-500/20"
                                style={{
                                    fontFamily: "var(--font-manuscript), serif",
                                    maxHeight: "300px"
                                }}
                            >
                                <pre className="whitespace-pre-wrap">{translation.corrected_text}</pre>
                            </div>
                        </details>
                    )}
                </div>

                {/* Right: Translation */}
                <div className="lg:w-1/2 p-6 overflow-y-auto">
                    <h3 className="text-lg text-[var(--gold)] mb-4" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                        Translation
                    </h3>

                    <div className="prose prose-invert max-w-none text-[var(--parchment)]" style={{ fontFamily: "var(--font-manuscript), serif" }}>
                        <ReactMarkdown>
                            {translation.llm_response || "No translation available."}
                        </ReactMarkdown>
                    </div>

                    {/* LLM Note section */}
                    {translation.note && (
                        <div className="mt-4 p-5 rounded-lg border shadow-inner" style={{ background: 'rgba(61, 41, 20, 0.6)', borderColor: 'rgba(201, 162, 39, 0.2)' }}>
                            <h4 className="text-sm font-semibold mb-3 flex items-center gap-2" style={{ fontFamily: "var(--font-cinzel), serif", color: '#f5f0e6' }}>
                                <span style={{ color: '#c9a227' }}>💡</span> Translator&apos;s Note
                            </h4>
                            <div className="prose prose-sm prose-invert max-w-none" style={{ color: '#d4c5a9', fontFamily: "var(--font-cormorant), serif" }}>
                                <ReactMarkdown>
                                    {translation.note}
                                </ReactMarkdown>
                            </div>
                        </div>
                    )}

                    {/* Prompt section */}
                    {translation.prompt && (
                        <div className="mt-6 pt-4 border-t border-[var(--border-ornate)]">
                            <h4 className="text-sm text-[var(--gold)]/80 mb-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                Prompt Used
                            </h4>
                            <p className="text-sm" style={{ color: '#d4c5a9', fontFamily: "var(--font-cormorant), serif" }}>
                                {translation.prompt}
                            </p>
                        </div>
                    )}

                    {/* RAG Context (if available) */}
                    {translation.rag_context && translation.rag_context.length > 0 && (
                        <details className="mt-4 pb-6 group">
                            <summary className="cursor-pointer text-sm hover:opacity-80 flex items-center gap-2" style={{ fontFamily: "var(--font-cinzel), serif", color: '#c9a227' }}>
                                <span className="transform transition-transform group-open:rotate-90">▶</span> Reference Context ({translation.rag_context.length} sources)
                            </summary>
                            <div className="mt-4 space-y-3">
                                {translation.rag_context.map((ctx, idx) => (
                                    <div key={`rag-ctx-${idx}-${ctx.substring(0, 20)}`} className="p-4 rounded-lg border shadow-inner prose prose-sm prose-invert max-w-none" style={{ background: 'rgba(26, 21, 16, 0.4)', borderColor: 'rgba(201, 162, 39, 0.2)', color: '#d4c5a9', fontFamily: "var(--font-cormorant), serif" }}>
                                        <ReactMarkdown>{ctx}</ReactMarkdown>
                                    </div>
                                ))}
                            </div>
                        </details>
                    )}

                    {!isModal && (
                        <div className="mt-8 pt-6 border-t border-[var(--border-ornate)] flex items-center justify-between opacity-60">
                            <span className="text-[var(--parchment-dark)] text-sm italic" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                                Translated via Interpres
                            </span>
                            <Link href="/" className="text-[var(--gold)] text-sm hover:underline" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                Enter the Scriptorium
                            </Link>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

export default function TranslationModal({ translation, onClose }: TranslationModalProps) {
    // Close on escape key
    const handleKeyDown = useCallback((e: KeyboardEvent) => {
        if (e.key === "Escape" && onClose) onClose();
    }, [onClose]);

    useEffect(() => {
        document.addEventListener("keydown", handleKeyDown);
        document.body.style.overflow = "hidden";
        return () => {
            document.removeEventListener("keydown", handleKeyDown);
            document.body.style.overflow = "auto";
        };
    }, [handleKeyDown]);

    if (!translation) return null;

    return (
        <div
            className="fixed inset-0 z-[100] flex items-center justify-center p-4"
            onClick={onClose}
        >
            {/* Backdrop */}
            <div className="absolute inset-0 bg-black/80 backdrop-blur-sm" />
            <TranslationView translation={translation} onClose={onClose} isModal={true} />
        </div>
    );
}
