import type { Metadata } from "next";

export const metadata: Metadata = {
    title: "Prompt Gallery — Interpres",
    description: "Create and manage reusable prompt templates for manuscript transcription.",
};

export default function PromptsLayout({ children }: { children: React.ReactNode }) {
    return children;
}
