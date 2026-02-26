import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { TranslationView } from "@/components/TranslationModal";
import { Translation } from "@/lib/types";

export const metadata: Metadata = {
    title: "Shared Translation — Interpres",
    description: "View a shared medieval manuscript transcription and translation.",
};

// Since this is a server component, we need the full URL or internal URL to the backend.
// In docker, backend is accessible at http://backend:8000
const getApiUrl = () => {
    return process.env.INTERNAL_API_URL || "http://backend:8000";
};

async function getSharedTranslation(shareId: string): Promise<Translation | null> {
    try {
        const apiUrl = getApiUrl();
        const fetchUrl = `${apiUrl}/public/translations/${shareId}`;

        // Fetch fresh data, do not cache. We want immediate revocation if unshared.
        const res = await fetch(fetchUrl, { cache: "no-store" });
        if (!res.ok) {
            return null;
        }
        return res.json();
    } catch (e) {
        console.error("Failed to fetch translation", e);
        return null;
    }
}

export default async function SharedTranslationPage({ params }: { params: Promise<{ share_id: string }> }) {
    const { share_id } = await params;
    const translation = await getSharedTranslation(share_id);

    if (!translation) {
        notFound();
    }

    return (
        <div className="min-h-screen bg-[#1a1510] flex flex-col items-center justify-start p-4 md:p-8">
            <TranslationView translation={translation} isModal={false} />
        </div>
    );
}
