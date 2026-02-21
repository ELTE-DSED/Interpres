import type { Metadata } from "next";

export const metadata: Metadata = {
    title: "Jobs — Interpres",
    description: "View and manage your batch transcription jobs.",
};

export default function JobsLayout({ children }: { children: React.ReactNode }) {
    return children;
}
