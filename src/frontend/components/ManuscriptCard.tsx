"use client";

import Image from "next/image";
import { useState } from "react";
import { toast } from "sonner";
import { API_URL } from "@/lib/types";

interface ManuscriptCardProps {
    id: number;
    imageName: string | null;
    imagePath: string | null;
    ocrModel: string | null;
    correctionModel: string | null;
    ragModel: string | null;
    llmModel: string | null;
    llmResponse: string | null;
    createdAt: string;
    isShared?: boolean;
    shareId?: string | null;
    onExpand: (id: number) => void;
    onDelete: (id: number) => void;
    onToggleShare?: (id: number, currentlyShared: boolean) => void;
}


export default function ManuscriptCard({
    id,
    imageName,
    imagePath,
    ocrModel,
    correctionModel,
    ragModel,
    llmModel,
    llmResponse,
    createdAt,
    isShared = false,
    shareId = null,
    onExpand,
    onDelete,
    onToggleShare,
}: ManuscriptCardProps) {
    const [isHovered, setIsHovered] = useState(false);

    const formatDate = (dateStr: string) => {
        const date = new Date(dateStr);
        return new Intl.DateTimeFormat("en-US", {
            month: "short",
            day: "numeric",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        }).format(date);
    };

    const truncateText = (text: string | null, maxLength: number = 100) => {
        if (!text) return "No translation available";
        return text.length > maxLength ? text.slice(0, maxLength) + "..." : text;
    };

    const getModelBadgeColor = (model: string | null) => {
        if (!model) return "bg-[var(--deep-brown)]";
        if (model.toLowerCase().includes("gemini")) return "bg-gradient-to-r from-[#722f37]/90 to-[#8b3a42]/90 border border-[#c9a227]/40";
        if (model.toLowerCase().includes("openai") || model.toLowerCase().includes("gpt")) return "bg-gradient-to-r from-emerald-900/80 to-emerald-800/80 border border-emerald-500/30";
        if (model.toLowerCase().includes("paddle")) return "bg-gradient-to-r from-orange-900/80 to-orange-800/80 border border-orange-500/30";
        return "bg-[var(--deep-brown)] border border-[var(--border-ornate)]";
    };

    return (
        <div
            className={`
        group relative overflow-hidden rounded-xl cursor-pointer
        bg-gradient-to-br from-[#2a2015] to-[#1a1510]
        border border-[var(--border-ornate)]
        transition-all duration-300 ease-out
        ${isHovered ? "shadow-xl shadow-[var(--gold)]/15 -translate-y-1 border-[var(--gold)]/50" : "shadow-lg hover:shadow-xl"}
      `}
            onMouseEnter={() => setIsHovered(true)}
            onMouseLeave={() => setIsHovered(false)}
            onClick={() => onExpand(id)}
            onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onExpand(id);
                }
            }}
            role="button"
            tabIndex={0}
            aria-label={`View manuscript ${imageName || "Untitled"}`}
        >
            {/* Decorative corner accent */}
            <div
                className="absolute top-0 right-0 w-16 h-16 pointer-events-none z-10 opacity-40 group-hover:opacity-70 transition-opacity duration-300"
                style={{
                    background: 'linear-gradient(225deg, rgba(201, 162, 39, 0.3) 0%, transparent 60%)',
                }}
            />

            {/* Image thumbnail with sepia overlay */}
            <div className="relative h-48 overflow-hidden">
                {imagePath ? (
                    <>
                        <Image
                            src={`${API_URL}/uploads/${imagePath}`}
                            alt={imageName || "Manuscript"}
                            fill
                            unoptimized
                            className="object-cover transition-transform duration-500 group-hover:scale-110"
                            style={{ filter: "sepia(20%)" }}
                            sizes="(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 33vw"
                        />
                        {/* Bottom gradient overlay */}
                        <div className="absolute inset-0 bg-gradient-to-t from-[#1a1510] via-[#1a1510]/30 to-transparent" />
                        {/* Side vignette */}
                        <div className="absolute inset-0 bg-gradient-to-r from-[#1a1510]/20 via-transparent to-[#1a1510]/20" />
                    </>
                ) : (
                    <div className="h-full flex items-center justify-center bg-[var(--deep-brown)]">
                        <svg className="w-12 h-12 text-[var(--parchment-dark)]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                        </svg>
                    </div>
                )}

                {/* Model badges */}
                <div className="absolute top-3 left-3 flex flex-wrap gap-1.5 max-w-[calc(100%-3rem)]">
                    {ocrModel && ocrModel.toLowerCase() !== "skip" && (
                        <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full bg-orange-950/70 text-orange-200 border border-orange-500/30 backdrop-blur-sm">
                            {ocrModel}
                        </span>
                    )}
                    {correctionModel && correctionModel.toLowerCase() !== "skip" && (
                        <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full bg-teal-950/70 text-teal-200 border border-teal-500/30 backdrop-blur-sm">
                            {correctionModel}
                        </span>
                    )}
                    {ragModel && ragModel.toLowerCase() !== "skip" && (
                        <span className="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full bg-sky-950/70 text-sky-200 border border-sky-500/30 backdrop-blur-sm">
                            RAG
                        </span>
                    )}
                    {llmModel && (
                        <span className={`px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full text-white/90 backdrop-blur-sm ${getModelBadgeColor(llmModel)}`}>
                            {llmModel}
                        </span>
                    )}
                </div>

                {/* Delete button (appears on hover) */}
                <button
                    onClick={(e) => {
                        e.stopPropagation();
                        onDelete(id);
                    }}
                    className={`
            absolute top-3 right-3 p-1.5 rounded-full
            bg-red-900/80 text-red-200 
            opacity-0 group-hover:opacity-100
            transition-all duration-200
            hover:bg-red-800 hover:scale-110
          `}
                >
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                    </svg>
                </button>
            </div>

            {/* Content */}
            <div className="p-4 pt-3 space-y-2">
                {/* Title / Filename with gold accent underline */}
                <div>
                    <h3 className="text-[var(--gold)] font-medium truncate" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                        {imageName || "Untitled Manuscript"}
                    </h3>
                    <div
                        className="h-px mt-1.5 w-12 group-hover:w-20 transition-all duration-300"
                        style={{ background: 'linear-gradient(90deg, var(--gold), transparent)' }}
                    />
                </div>

                {/* Translation preview */}
                <p className="text-[var(--parchment)] text-sm leading-relaxed line-clamp-3" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                    {truncateText(llmResponse, 120)}
                </p>

                {/* Divider before footer */}
                <div className="h-px w-full" style={{ background: 'linear-gradient(90deg, transparent, var(--border-ornate), transparent)' }} />

                {/* Footer with date */}
                <div className={`flex items-center justify-between text-xs text-[var(--parchment-mid)] ${onToggleShare ? 'mb-1' : ''}`}>
                    <span>{formatDate(createdAt)}</span>
                    <span className="flex items-center gap-1 text-[var(--gold)]/60 group-hover:text-[var(--gold)] transition-colors">
                        <span>View</span>
                        <svg className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                        </svg>
                    </span>
                </div>

                {/* Sharing Footer */}
                {onToggleShare && (
                    <div className="pt-2 border-t border-[var(--border-ornate)] flex items-center justify-between" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center gap-2">
                            <button
                                onClick={(e) => { e.stopPropagation(); onToggleShare(id, isShared); }}
                                className={`w-8 h-4 rounded-full relative transition-colors ${isShared ? 'bg-[var(--gold)]' : 'bg-[#1a1510] border border-[var(--border-ornate)]'}`}
                            >
                                <div className={`absolute top-[1px] left-[1.5px] w-3 h-3 bg-[var(--parchment)] rounded-full transition-transform ${isShared ? 'translate-x-4' : 'translate-x-0'}`} />
                            </button>
                            <span className="text-xs text-[var(--parchment-mid)]">{isShared ? 'Public' : 'Private'}</span>
                        </div>
                        {isShared && shareId && (
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    const url = `${window.location.origin}/share/${shareId}`;
                                    navigator.clipboard.writeText(url);
                                    toast.success("Link copied to clipboard!");
                                }}
                                className="text-xs text-[var(--gold)] hover:text-white transition-colors flex items-center gap-1 bg-[var(--gold)]/10 px-2 py-1 rounded-md border border-[var(--gold)]/20"
                            >
                                <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
                                Copy Link
                            </button>
                        )}
                    </div>
                )}
            </div>
        </div>
    );
}
