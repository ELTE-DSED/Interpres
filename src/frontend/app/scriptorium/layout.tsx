import type { Metadata } from "next";

export const metadata: Metadata = {
    title: "Scriptorium — Interpres",
    description: "Upload and transcribe medieval Latin manuscripts using AI-powered OCR and translation.",
};

export default function ScriptoriumLayout({ children }: { children: React.ReactNode }) {
    return children;
}
