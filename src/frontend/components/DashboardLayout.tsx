"use client";

import { ReactNode } from "react";
import { usePathname } from "next/navigation";
import Sidebar from "./Sidebar";
import Footer from "./Footer";

interface DashboardLayoutProps {
    children: ReactNode;
}

export default function DashboardLayout({ children }: DashboardLayoutProps) {
    const pathname = usePathname();
    const isLandingPage = pathname === "/";

    return (
        <div className="h-screen flex bg-[var(--background)] overflow-hidden">
            {/* Sidebar - fixed position */}
            {!isLandingPage && <Sidebar />}

            {/* Main content area - takes remaining space and scrolls */}
            <main className={`flex-1 h-screen overflow-y-auto scroll-smooth ${!isLandingPage ? 'ml-64' : ''}`}>
                {/* Decorative top border */}
                {!isLandingPage && (
                    <div className="h-1 bg-gradient-to-r from-[var(--gold)]/0 via-[var(--gold)]/30 to-[var(--gold)]/0"></div>
                )}

                {/* Content wrapper with parchment texture effect */}
                <div className="relative min-h-full">
                    {/* Subtle parchment grain overlay */}
                    <div
                        className="absolute inset-0 opacity-[0.02] pointer-events-none"
                        style={{
                            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 400 400' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noiseFilter'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noiseFilter)'/%3E%3C/svg%3E")`,
                        }}
                    />

                    {/* Actual content */}
                    <div className="relative z-10 flex flex-col min-h-full">
                        {children}
                        {!isLandingPage && <Footer />}
                    </div>
                </div>
            </main>
        </div>
    );
}
