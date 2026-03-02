"use client";

import { useEffect } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { setToken } from "@/lib/auth";
import { Suspense } from "react";

function CallbackHandler() {
    const searchParams = useSearchParams();
    const router = useRouter();

    useEffect(() => {
        const token = searchParams.get("token");
        if (token) {
            setToken(token);
            // Hard redirect ensures AuthProvider mounts with fresh token
            window.location.href = "/scriptorium";
        } else {
            window.location.href = "/?error=no_token";
        }
    }, [searchParams]);

    return (
        <div className="flex items-center justify-center h-screen bg-[#0d0a07]">
            <div className="w-12 h-12 border-2 border-[var(--gold)]/30 border-t-[var(--gold)] rounded-full animate-spin" />
        </div>
    );
}

export default function AuthCallbackPage() {
    return (
        <Suspense fallback={
            <div className="flex items-center justify-center h-screen bg-[#0d0a07]">
                <div className="w-12 h-12 border-2 border-[var(--gold)]/30 border-t-[var(--gold)] rounded-full animate-spin" />
            </div>
        }>
            <CallbackHandler />
        </Suspense>
    );
}
