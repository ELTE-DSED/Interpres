import type { Metadata } from "next";

export const metadata: Metadata = {
    title: "Translation History — Interpres",
    description: "Browse your past transcription and translation results.",
};

export default function HistoryLayout({ children }: { children: React.ReactNode }) {
    return children;
}
