"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import ReactMarkdown from "react-markdown";
import UserMenu from "@/components/UserMenu";
import PipelineStage from "@/components/PipelineStage";
import PageHeader from "@/components/PageHeader";

import { Job, API_URL } from "@/lib/types";
import { useUser } from "@/lib/hooks";
import { toast } from "sonner";

function formatTimeAgo(dateString: string) {
    if (!dateString) return "Unknown";
    // Convert UTC string to local date
    const date = new Date(dateString.endsWith('Z') ? dateString : dateString + 'Z');
    const now = new Date();
    const diffInSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);

    if (isNaN(diffInSeconds)) return "Unknown";
    if (diffInSeconds < 60) return "Just now";

    const diffInMinutes = Math.floor(diffInSeconds / 60);
    if (diffInMinutes < 60) return `${diffInMinutes}m ago`;

    const diffInHours = Math.floor(diffInMinutes / 60);
    if (diffInHours < 24) return `${diffInHours}h ago`;

    const diffInDays = Math.floor(diffInHours / 24);
    return `${diffInDays}d ago`;
}

export default function JobsDashboard() {
    const { isAuthenticated, handleLogin } = useUser();

    const [jobs, setJobs] = useState<Job[]>([]);
    const [loading, setLoading] = useState(true);
    const [expandedJobId, setExpandedJobId] = useState<string | null>(null);

    const fetchJobs = useCallback(async () => {
        if (!isAuthenticated) return;
        try {
            const res = await fetch(`${API_URL}/jobs`, { credentials: "include" });
            if (res.ok) {
                const data = await res.json();
                setJobs(data);
            }
        } catch (err) {
            console.error("Failed to fetch jobs:", err);
        } finally {
            setLoading(false);
        }
    }, [isAuthenticated]);

    const handleDeleteJob = async (id: string) => {
        toast("Permanently delete this job?", {
            description: "This action cannot be undone.",
            action: {
                label: "Delete",
                onClick: async () => {
                    try {
                        const res = await fetch(`${API_URL}/jobs/${id}`, {
                            method: 'DELETE',
                            credentials: 'include',
                        });
                        if (res.ok) {
                            setJobs(prev => prev.filter(j => j.id !== id));
                            toast.success("Job deleted");
                            fetchJobs();
                        } else {
                            toast.error("Failed to delete job");
                        }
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

    const jobsRef = useRef(jobs);
    useEffect(() => {
        jobsRef.current = jobs;
    }, [jobs]);

    // Poll for job updates if there are active jobs
    useEffect(() => {
        if (!isAuthenticated) return;

        fetchJobs();

        const interval = setInterval(() => {
            const hasActive = jobsRef.current.some((j: Job) => ['queued', 'processing', 'cancelling'].includes(j.status));
            if (hasActive) {
                fetchJobs();
            }
        }, 5000);

        return () => clearInterval(interval);
    }, [isAuthenticated, fetchJobs]);

    return (
        <div
            className="min-h-screen p-6 md:p-8 relative"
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
                {/* Header */}
                <header className="mb-8">
                    <div className="flex items-center justify-between mb-4">
                        <PageHeader title="TABULA OPERATIONUM" />

                        <div className="flex items-center gap-3">
                            <UserMenu />
                        </div>
                    </div>

                    <div className="text-center mb-12">
                        <h1
                            className="text-5xl md:text-6xl font-bold mb-3 tracking-wider"
                            style={{
                                fontFamily: "var(--font-cinzel), 'Cinzel', serif",
                                color: '#c9a227',
                                textShadow: '0 2px 20px rgba(201, 162, 39, 0.3)',
                            }}
                        >
                            PIPELINE JOBS
                        </h1>
                        <p className="text-lg md:text-xl italic" style={{ color: 'var(--parchment-mid)', fontFamily: "var(--font-cormorant), serif" }}>
                            Your Transcription & Analysis Status
                        </p>

                        {/* Gold divider */}
                        <div
                            className="max-w-xs mx-auto mt-4 h-0.5"
                            style={{ background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)' }}
                        />
                    </div>
                </header>

                {/* Main Content */}
                <main className="flex-1 relative">

                    {!isAuthenticated && (
                        <div className="text-center py-20 flex flex-col items-center gap-6">
                            <p className="text-[var(--burgundy)] text-lg">Please log in to view your jobs</p>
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
                        </div>
                    )}

                    {isAuthenticated && (loading ? (
                        <div className="flex justify-center py-20">
                            <div className="animate-spin w-10 h-10 border-4 border-[#c9a227] border-t-transparent rounded-full" />
                        </div>
                    ) : jobs.length === 0 ? (
                        <div className="text-center py-20">
                            <div className="w-24 h-24 mx-auto mb-6 rounded-full bg-[var(--deep-brown)] flex items-center justify-center">
                                <svg className="w-12 h-12 text-[var(--parchment-dark)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M8 21h12a2 2 0 0 0 2-2v-2H10v2a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v3h4" />
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M19 17V5a2 2 0 0 0-2-2H4" />
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M12 9h4" />
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M12 13h4" />
                                </svg>
                            </div>
                            <h3 className="text-xl text-[#c9a227] mb-2" style={{ fontFamily: "'Cinzel', serif" }}>No Jobs Found</h3>
                            <p className="text-[#8b7355]">You haven&apos;t run any transcriptions yet.</p>
                        </div>
                    ) : (
                        <div className="space-y-4">
                            {jobs.map((job) => {
                                const isExpanded = expandedJobId === job.id;
                                const isBatch = !!job.result_json?.items;
                                const stages = ['ocr', 'correction', 'rag', 'llm'] as const;
                                const completedStages = stages.filter(s => ['completed', 'skipped'].includes(job.result_json?.pipeline_status?.[s] || '')).length;
                                const totalStages = 4;
                                const isRunning = ['processing', 'queued', 'cancelling'].includes(job.status);

                                // Progress Calculation
                                let progressPercent = 0;
                                if (isBatch) {
                                    const currentItem = job.result_json?.progress?.current || 0;
                                    const totalItems = job.result_json?.progress?.total || job.result_json?.items?.length || 1;
                                    progressPercent = isRunning ? (currentItem / totalItems) * 100 : (job.status === 'completed' ? 100 : 0);
                                } else {
                                    progressPercent = isRunning ? (completedStages / totalStages) * 100 : (job.status === 'completed' ? 100 : 0);
                                }

                                return (
                                    <div
                                        key={job.id}
                                        className={`group p-6 rounded-xl bg-[#1a1510] border transition relative overflow-hidden cursor-pointer ${isExpanded ? 'border-[#c9a227]' : 'border-[#2a2218] hover:border-[#c9a227]/50'}`}
                                        onClick={() => setExpandedJobId(isExpanded ? null : job.id)}
                                    >
                                        {/* Background Progress Bar for processing jobs */}
                                        {isRunning && (
                                            <div
                                                className="absolute bottom-0 left-0 h-1 bg-amber-600/50 transition-all duration-500"
                                                style={{ width: `${progressPercent}%` }}
                                            />
                                        )}

                                        <div className="flex justify-between items-start mb-2">
                                            <div>
                                                <div className="flex items-center gap-3 mb-2">
                                                    <span className={`px-3 py-1 text-xs uppercase tracking-wider rounded-full border ${getStatusStyles(job.status)}`} style={{ fontFamily: "'Cinzel', serif" }}>
                                                        {job.status}
                                                    </span>
                                                    <span className="text-xs text-[#8b7355] font-mono">{job.id.substring(0, 8)}...</span>
                                                </div>
                                                <h3 className="text-lg font-medium text-[#f5f0e6]" style={{ fontFamily: "'Cinzel', serif" }}>
                                                    {isBatch ? 'Batch Transcription' : 'Single Manuscript Transcription'}
                                                </h3>
                                            </div>
                                            <div className="text-right flex flex-col items-end gap-2">
                                                <div className="text-sm text-[#d4c5a9]">
                                                    {formatTimeAgo(job.created_at)}
                                                </div>
                                                <div className="flex items-center gap-1">
                                                    <button
                                                        onClick={(e) => {
                                                            e.stopPropagation();
                                                            handleDeleteJob(job.id);
                                                        }}
                                                        className="p-1.5 rounded-full hover:bg-red-900/30 text-red-500 opacity-0 group-hover:opacity-100 transition-all"
                                                        title="Delete Job"
                                                    >
                                                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                                        </svg>
                                                    </button>
                                                    <button
                                                        className="p-1 rounded-full hover:bg-white/5 text-[#8b7355] transition-transform"
                                                        style={{ transform: isExpanded ? 'rotate(180deg)' : 'rotate(0deg)' }}
                                                    >
                                                        <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                                                        </svg>
                                                    </button>
                                                </div>
                                            </div>
                                        </div>

                                        {/* Summary Progress Text */}
                                        <div className="flex justify-between text-sm text-[#8b7355] mt-2 border-t border-[#2a2218] pt-3">
                                            <span>{isBatch ? 'Batch Progress' : 'Pipeline Progress'}</span>
                                            <span>
                                                {isBatch
                                                    ? `${job.result_json?.progress?.current || 0} / ${job.result_json?.progress?.total || job.result_json?.items?.length || 0} files`
                                                    : `${completedStages} / 4 stages`}
                                            </span>
                                        </div>

                                        {/* Expanded Details View */}
                                        {isExpanded && (
                                            <div className="mt-6 pt-6 border-t border-[#2a2218] animate-in slide-in-from-top-4 duration-300">
                                                {/* Results or Errors */}
                                                {job.status === 'failed' && job.result_json?.error && (
                                                    <div className="mb-6 p-4 rounded-lg bg-red-900/10 border border-red-900/30 text-sm text-red-400">
                                                        Error: {job.result_json.error}
                                                    </div>
                                                )}

                                                {isBatch ? (
                                                    <div className="space-y-3">
                                                        <h4 className="text-[var(--gold)] font-semibold mb-4" style={{ fontFamily: "'Cinzel', serif" }}>Batch Documents</h4>

                                                        {/* Scrollable Container for massive batches */}
                                                        <div className="max-h-96 overflow-y-auto pr-2 space-y-2 custom-scrollbar">
                                                            {/* Render completed/failed items */}
                                                            {job.result_json?.items?.map((item, idx) => (
                                                                <div key={idx} className={`p-3 rounded border flex flex-col gap-2 transition-all ${item.status === 'failed' ? 'bg-red-950/20 border-red-900/40' : 'bg-[#2a2218]/50 border-[#4a3b2c]/30'}`}>
                                                                    <div className="flex items-center justify-between">
                                                                        <div className="flex items-center gap-3">
                                                                            <span className="text-[#8b7355] font-mono text-sm w-4">{idx + 1}.</span>
                                                                            <span className="text-[var(--gold)]">
                                                                                {item.status === 'completed' && <svg className="w-5 h-5 text-green-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>}
                                                                                {item.status === 'failed' && <svg className="w-5 h-5 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" /></svg>}
                                                                            </span>
                                                                            <span className="text-[#f5f0e6] text-sm break-all">{item.filename}</span>
                                                                        </div>
                                                                        <span className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded border min-w-max ${getStatusStyles(item.status)}`}>
                                                                            {item.status}
                                                                        </span>
                                                                    </div>
                                                                    {item.status === 'failed' && item.error && (
                                                                        <div className="ml-12 mt-1 p-2 rounded bg-red-950/50 border border-red-900/30 text-xs text-red-400 font-mono break-all line-clamp-2 hover:line-clamp-none">
                                                                            {item.error}
                                                                        </div>
                                                                    )}
                                                                </div>
                                                            ))}

                                                            {/* Render currently processing items */}
                                                            {job.result_json?.progress?.processing_files?.map((filename: string, idx: number) => (
                                                                <div key={`proc-${idx}`} className="flex items-center justify-between p-3 rounded bg-[#2a2218]/50 border border-amber-500/30 shadow-[0_0_10px_rgba(245,158,11,0.1)]">
                                                                    <div className="flex items-center gap-3">
                                                                        <span className="text-[#8b7355] font-mono text-sm w-4">{(job.result_json?.items?.length || 0) + idx + 1}.</span>
                                                                        <span className="text-amber-500 animate-spin">
                                                                            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                                                                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                                                                            </svg>
                                                                        </span>
                                                                        <span className="text-[#f5f0e6] text-sm italic opacity-80 break-all">{filename}</span>
                                                                    </div>
                                                                    <span className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded border ${getStatusStyles('processing')}`}>
                                                                        processing
                                                                    </span>
                                                                </div>
                                                            ))}

                                                            {/* Render remaining queued files simply as skeletons based on total count */}
                                                            {(() => {
                                                                const completedCount = job.result_json?.items?.length || 0;
                                                                const processingCount = job.result_json?.progress?.processing_files?.length || 0;
                                                                const totalCount = job.result_json?.progress?.total || job.result_json?.items?.length || 0;
                                                                const queuedCount = Math.max(0, totalCount - completedCount - processingCount);

                                                                if (queuedCount <= 0 || job.status === 'completed' || job.status === 'failed') return null;

                                                                return Array.from({ length: queuedCount }).map((_, idx) => (
                                                                    <div key={`queued-${idx}`} className="flex items-center justify-between p-3 rounded bg-[#2a2218]/30 border border-[#4a3b2c]/20 opacity-50">
                                                                        <div className="flex items-center gap-3">
                                                                            <span className="text-[#8b7355] font-mono text-sm w-4">{completedCount + processingCount + idx + 1}.</span>
                                                                            <span className="text-[#8b7355]">
                                                                                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
                                                                            </span>
                                                                            <span className="text-[#8b7355] text-sm italic">Waiting in queue...</span>
                                                                        </div>
                                                                        <span className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded border ${getStatusStyles('queued')}`}>
                                                                            queued
                                                                        </span>
                                                                    </div>
                                                                ));
                                                            })()}
                                                        </div>

                                                        {(!job.result_json?.items && !job.result_json?.progress?.processing_files) && (
                                                            <div className="text-center p-4 text-[#8b7355] italic text-sm border border-[#4a3b2c]/30 rounded bg-[#2a2218]/30">
                                                                Initializing batch files...
                                                            </div>
                                                        )}
                                                    </div>
                                                ) : (
                                                    <div className="space-y-4">
                                                        <h4 className="text-[var(--gold)] font-semibold mb-4" style={{ fontFamily: "'Cinzel', serif" }}>Pipeline Stages</h4>

                                                        <PipelineStage
                                                            title="OCR Extraction"
                                                            stepNumber={1}
                                                            status={job.result_json?.pipeline_status?.ocr || (job.status === 'completed' ? 'completed' : 'idle')}
                                                            output={job.result_json?.partial_results?.ocr_text || job.result_json?.pipeline_result?.ocr_text || (job.result_json?.pipeline_status?.ocr === 'running' ? '...' : undefined)}
                                                        />
                                                        <PipelineStage
                                                            title="Text Correction"
                                                            stepNumber={2}
                                                            status={job.result_json?.pipeline_status?.correction || (job.status === 'completed' ? 'completed' : 'idle')}
                                                            output={job.result_json?.partial_results?.corrected_text || job.result_json?.pipeline_result?.corrected_text || (job.result_json?.pipeline_status?.correction === 'running' ? '...' : undefined)}
                                                        />
                                                        <PipelineStage
                                                            title="RAG Retrieval"
                                                            stepNumber={3}
                                                            status={job.result_json?.pipeline_status?.rag || (job.status === 'completed' ? 'completed' : 'idle')}
                                                            output={
                                                                Array.isArray(job.result_json?.partial_results?.rag_context) ? job.result_json.partial_results.rag_context.join('\n\n') :
                                                                    Array.isArray(job.result_json?.pipeline_result?.rag_context) ? job.result_json.pipeline_result.rag_context.join('\n\n') :
                                                                        (job.result_json?.pipeline_status?.rag === 'running' ? '...' : undefined)
                                                            }
                                                        />
                                                        <PipelineStage
                                                            title="LLM Translation"
                                                            stepNumber={4}
                                                            status={job.result_json?.pipeline_status?.llm || (job.status === 'completed' ? 'completed' : 'idle')}
                                                            output={job.result_json?.partial_results?.translation || job.result_json?.pipeline_result?.translation || (job.result_json?.pipeline_status?.llm === 'running' ? '...' : undefined)}
                                                        />

                                                        {(job.result_json?.partial_results?.note || job.result_json?.pipeline_result?.note) && (
                                                            <div className="mt-4 p-4 rounded-lg bg-[var(--deep-brown)] border border-[var(--gold)]/20 shadow-inner">
                                                                <h4 className="text-sm text-[var(--gold)]/80 mb-2 flex items-center gap-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                                                                    <span>💡</span> Translator&apos;s Note
                                                                </h4>
                                                                <div className="text-sm text-[var(--parchment-dark)] italic" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                                                                    <ReactMarkdown>
                                                                        {(job.result_json?.partial_results?.note || job.result_json?.pipeline_result?.note)!}
                                                                    </ReactMarkdown>
                                                                </div>
                                                            </div>
                                                        )}
                                                    </div>
                                                )}
                                            </div>
                                        )}
                                    </div>
                                );
                            })}
                        </div>
                    ))}
                </main>

            </div>
        </div>
    );
}

function getStatusStyles(status: string) {
    switch (status) {
        case 'completed':
            return 'bg-green-900/20 text-green-400 border-green-500/30';
        case 'failed':
            return 'bg-red-900/20 text-red-400 border-red-500/30';
        case 'processing':
        case 'queued':
            return 'bg-amber-900/20 text-amber-400 border-amber-500/30 animate-pulse';
        case 'cancelled':
        case 'cancelling':
            return 'bg-gray-800 text-gray-400 border-gray-600';
        default:
            return 'bg-[#2a2218] text-[#8b7355] border-[#4a3b2c]';
    }
}
