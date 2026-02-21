import type { Metadata } from "next";

export const metadata: Metadata = {
    title: "Library — Interpres",
    description: "Manage your knowledge base collections for RAG-enhanced translations.",
};

export default function LibraryLayout({ children }: { children: React.ReactNode }) {
    return children;
}
