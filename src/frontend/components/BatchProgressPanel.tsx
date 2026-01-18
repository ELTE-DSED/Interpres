"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Job, JobResult, API_URL } from "@/lib/types";
import TranslationModal from "@/components/TranslationModal";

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
    final_prompt: string | null;
    created_at: string;
}

interface BatchProgressPanelProps {
    job: Job;
    files: File[];
    onReset: () => void;
}

export default function BatchProgressPanel({ job, files, onReset }: BatchProgressPanelProps) {
    const [selectedTranslation, setSelectedTranslation] = useState<Translation | null>(null);
    const [loadingTranslationId, setLoadingTranslationId] = useState<string | null>(null);

    const completedItems = job.result?.items || [];
    const progress = job.result?.progress;
    const totalFiles = progress?.total || files.length;
    const currentIndex = progress?.current || completedItems.length;
    const percentComplete = totalFiles > 0 ? Math.round((currentIndex / totalFiles) * 100) : 0;

    const handleViewTranslation = async (translationId: string) => {
        setLoadingTranslationId(translationId);
        try {
            const token = localStorage.getItem("auth_token");
            const res = await fetch(`${API_URL}/translations/${translationId}`, {
                headers: token ? { Authorization: `Bearer ${token}` } : {},
            });
            if (res.ok) {
                const data = await res.json();
                setSelectedTranslation(data);
            }
        } catch (err) {
            console.error("Failed to fetch translation:", err);
        } finally {
            setLoadingTranslationId(null);
        }
    };

    // Create a merged list of all files with their status
    const fileStatuses = useMemo(() => {
        const statusMap = new Map<string, { status: string; translationId?: string }>();

        // Mark completed items
        completedItems.forEach(item => {
            statusMap.set(item.filename, {
                status: "completed",
                translationId: item.translation_id?.toString()
            });
        });

        // Build full list from original files
        return files.map((file) => {
            const existing = statusMap.get(file.name);
            if (existing) return { filename: file.name, ...existing };

            // Check if this file is currently being processed (concurrent)
            const isProcessing = progress?.processing_files?.includes(file.name) ||
                progress?.current_file === file.name;

            return {
                filename: file.name,
                status: isProcessing ? "processing" : "pending",
                translationId: undefined
            };
        });
    }, [files, completedItems, progress, job.status]);

    const isComplete = job.status === "completed";
    const isFailed = job.status === "failed";
    const isCancelling = job.status === "cancelling";
    const isCancelled = job.status === "cancelled";

    return (
        <>
            <div className="p-6 rounded-xl border border-[var(--gold)]/30 bg-gradient-to-b from-[#1a1510] to-[#0d0a07]">
                {/* Header */}
                <div className="flex items-center justify-between mb-4">
                    <h3
                        className="text-xl text-[var(--gold)]"
                        style={{ fontFamily: "var(--font-cinzel), serif" }}
                    >
                        Batch Processing
                    </h3>
                    <div className="flex items-center gap-2">
                        <span className="text-[var(--parchment-dark)] text-sm">
                            {currentIndex}/{totalFiles}
                        </span>
                        {isComplete && (
                            <span className="px-2 py-0.5 bg-green-900/40 text-green-400 text-xs rounded-full border border-green-700/50">
                                ✓ Complete
                            </span>
                        )}
                        {isFailed && (
                            <span className="px-2 py-0.5 bg-red-900/40 text-red-400 text-xs rounded-full border border-red-700/50">
                                ✗ Failed
                            </span>
                        )}
                        {isCancelling && (
                            <span className="px-2 py-0.5 bg-amber-900/40 text-amber-400 text-xs rounded-full border border-amber-700/50 animate-pulse">
                                ⏳ Cancelling
                            </span>
                        )}
                        {isCancelled && (
                            <span className="px-2 py-0.5 bg-gray-800/60 text-gray-400 text-xs rounded-full border border-gray-600/50">
                                ⏹ Cancelled
                            </span>
                        )}
                    </div>
                </div>

                {/* Overall Progress Bar */}
                <div className="mb-6">
                    <div className="h-3 bg-[#2a2015] rounded-full overflow-hidden border border-[var(--gold)]/20">
                        <div
                            className="h-full bg-gradient-to-r from-[#8b6914] via-[#c9a227] to-[#d4af37] transition-all duration-500 ease-out"
                            style={{ width: `${percentComplete}%` }}
                        />
                    </div>
                    <div className="flex justify-between mt-1 text-xs text-[var(--parchment-dark)]">
                        <span>{percentComplete}% complete</span>
                        {progress?.current_file && job.status === "processing" && (
                            <span className="text-amber-400 animate-pulse">
                                Processing: {progress.current_file}
                            </span>
                        )}
                    </div>
                </div>

                {/* File List */}
                <div className="space-y-2 max-h-80 overflow-y-auto pr-2 scrollbar-thin scrollbar-thumb-[var(--gold)]/30">
                    {fileStatuses.map((file, idx) => (
                        <div
                            key={idx}
                            className={`
                            flex items-center justify-between p-3 rounded-lg border transition-all
                            ${file.status === "completed"
                                    ? "bg-green-900/10 border-green-700/30"
                                    : file.status === "processing"
                                        ? "bg-amber-900/20 border-amber-500/40"
                                        : isCancelled
                                            ? "bg-gray-800/20 border-gray-700/30"
                                            : "bg-[#1a1510]/50 border-[var(--border-ornate)]"
                                }
                        `}
                        >
                            <div className="flex items-center gap-3 min-w-0">
                                {/* Status Icon */}
                                <div className="flex-shrink-0">
                                    {file.status === "completed" && (
                                        <div className="w-6 h-6 rounded-full bg-green-900/40 flex items-center justify-center">
                                            <svg className="w-4 h-4 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                                            </svg>
                                        </div>
                                    )}
                                    {file.status === "processing" && (
                                        <div className="w-6 h-6 rounded-full bg-amber-900/40 flex items-center justify-center animate-pulse">
                                            <div className="w-3 h-3 border-2 border-amber-400 border-t-transparent rounded-full animate-spin" />
                                        </div>
                                    )}
                                    {file.status === "pending" && !isCancelled && (
                                        <div className="w-6 h-6 rounded-full bg-[#2a2015] flex items-center justify-center">
                                            <div className="w-2 h-2 bg-[var(--parchment-dark)] rounded-full" />
                                        </div>
                                    )}
                                    {file.status === "pending" && isCancelled && (
                                        <div className="w-6 h-6 rounded-full bg-gray-800/40 flex items-center justify-center">
                                            <svg className="w-4 h-4 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                                            </svg>
                                        </div>
                                    )}
                                </div>

                                {/* Filename */}
                                <span className={`
                                truncate text-sm
                                ${file.status === "completed"
                                        ? "text-green-300"
                                        : file.status === "processing" ? "text-amber-300"
                                            : isCancelled ? "text-gray-500" : "text-[var(--parchment-dark)]"}
                            `}>
                                    {file.filename}
                                </span>
                            </div>

                            {/* Action/Status */}
                            <div className="flex-shrink-0 ml-2">
                                {file.status === "completed" && file.translationId && (
                                    <button
                                        onClick={() => handleViewTranslation(file.translationId!)}
                                        className="text-xs text-[var(--gold)] hover:text-[var(--gold-light)] transition-colors cursor-pointer"
                                        disabled={loadingTranslationId === file.translationId}
                                    >
                                        {loadingTranslationId === file.translationId ? "Loading..." : "View →"}
                                    </button>
                                )}
                                {file.status === "processing" && (
                                    <span className="text-xs text-amber-400 animate-pulse">
                                        Transcribing...
                                    </span>
                                )}
                                {file.status === "pending" && !isCancelled && (
                                    <span className="text-xs text-[var(--parchment-dark)]/60">
                                        Waiting
                                    </span>
                                )}
                                {file.status === "pending" && isCancelled && (
                                    <span className="text-xs text-gray-500">
                                        Skipped
                                    </span>
                                )}
                            </div>
                        </div>
                    ))}
                </div>

                {/* Actions */}
                {(isComplete || isCancelled) && (
                    <div className="mt-6 flex justify-center gap-4">
                        {isComplete && (
                            <Link
                                href="/history"
                                className="px-4 py-2 bg-[var(--gold)]/10 border border-[var(--gold)]/50 rounded-lg text-[var(--gold)] hover:bg-[var(--gold)]/20 transition-all text-sm"
                            >
                                View All in Archives
                            </Link>
                        )}
                        {isCancelled && (
                            <span className="px-4 py-2 text-gray-400 text-sm">
                                {currentIndex} of {totalFiles} files processed
                            </span>
                        )}
                        <button
                            onClick={onReset}
                            className="px-4 py-2 bg-[#1a1510] border border-[var(--border-ornate)] rounded-lg text-[var(--parchment)] hover:border-[var(--gold)]/50 transition-all text-sm cursor-pointer"
                        >
                            {isCancelled ? "Start New Batch" : "Process New Batch"}
                        </button>
                    </div>
                )}

                {isFailed && (
                    <div className="mt-6 text-center">
                        <p className="text-red-400 text-sm mb-3">
                            An error occurred during processing.
                        </p>
                        <button
                            onClick={onReset}
                            className="px-4 py-2 bg-red-900/30 border border-red-700/50 rounded-lg text-red-300 hover:bg-red-900/50 transition-all text-sm"
                        >
                            Try Again
                        </button>
                    </div>
                )}
            </div>

            {/* Translation Modal */}
            <TranslationModal
                translation={selectedTranslation}
                onClose={() => setSelectedTranslation(null)}
            />
        </>
    );
}
