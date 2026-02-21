"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";

// Lucide-style inline SVG icons
const HomeIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6" />
    </svg>
);



const HistoryIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
    </svg>
);

const KeyIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
    </svg>
);

const PromptsIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
    </svg>
);



const LibraryIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 14v3m4-3v3m4-3v3M3 21h18M3 10h18M3 7l9-4 9 4M4 10h16v11H4V10z" />
    </svg>
);

const JobsIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
    </svg>
);

interface NavItem {
    href: string;
    label: string;
    icon: React.ReactNode;
}

const navItems: NavItem[] = [
    { href: "/scriptorium", label: "Scriptorium", icon: <HomeIcon /> },
    { href: "/jobs", label: "Jobs", icon: <JobsIcon /> },
    { href: "/library", label: "Library", icon: <LibraryIcon /> },
    { href: "/history", label: "Archives", icon: <HistoryIcon /> },
    { href: "/prompts", label: "Prompts", icon: <PromptsIcon /> },
    { href: "/settings/api-keys", label: "API Keys", icon: <KeyIcon /> },
];

export default function Sidebar() {
    const pathname = usePathname();

    return (
        <aside className="fixed left-0 top-0 h-screen w-64 bg-gradient-to-b from-[#1a1510] to-[#0d0a07] border-r border-[var(--border-ornate)] flex flex-col z-50">
            {/* Logo / Brand */}
            <div className="p-6 border-b border-[var(--border-ornate)]">
                <Link href="/scriptorium" className="flex items-center gap-3 group">
                    {/* Brand Logo */}
                    <div className="w-10 h-10 rounded-lg overflow-hidden shadow-lg group-hover:shadow-[var(--gold)]/20 transition-all">
                        <Image
                            src="/images/logo.png"
                            alt="Interpres Logo"
                            width={40}
                            height={40}
                            className="w-full h-full object-cover"
                        />
                    </div>
                    <div>
                        <h1 className="text-xl font-bold text-[var(--gold)] tracking-wide" style={{ fontFamily: 'Cinzel, serif' }}>
                            Interpres
                        </h1>
                        <p className="text-xs text-[var(--parchment-dark)]">Medieval Latin OCR</p>
                    </div>
                </Link>
            </div>

            {/* Navigation */}
            <nav className="flex-1 p-4 space-y-2">
                {navItems.map((item) => {
                    const isActive = pathname === item.href;
                    return (
                        <Link
                            key={item.href}
                            href={item.href}
                            className={`
                flex items-center gap-3 px-4 py-3 rounded-lg transition-all duration-200
                ${isActive
                                    ? 'bg-gradient-to-r from-[var(--gold)]/20 to-transparent border-l-2 border-[var(--gold)] text-[var(--gold)]'
                                    : 'text-[var(--parchment)] hover:bg-[var(--deep-brown)]/50 hover:text-[var(--gold-light)]'
                                }
              `}
                        >
                            <span className={isActive ? 'text-[var(--gold)]' : 'text-[var(--parchment-dark)]'}>
                                {item.icon}
                            </span>
                            <span className="text-sm font-medium" style={{ fontFamily: 'Cinzel, serif' }}>
                                {item.label}
                            </span>
                        </Link>
                    );
                })}
            </nav>

            {/* Bottom section - decorative flourish */}
            <div className="p-4 border-t border-[var(--border-ornate)]">
                <div className="text-center text-[var(--parchment-dark)] text-xs">
                    {/* Decorative divider */}
                    <div className="flex items-center justify-center gap-2 mb-2">
                        <span className="w-8 h-px bg-gradient-to-r from-transparent to-[var(--gold)]/50"></span>
                        <span className="text-[var(--gold)]">❧</span>
                        <span className="w-8 h-px bg-gradient-to-l from-transparent to-[var(--gold)]/50"></span>
                    </div>
                    <p style={{ fontFamily: 'Cormorant Garamond, serif', fontStyle: 'italic' }}>
                        Translating the past
                    </p>
                </div>
            </div>
        </aside>
    );
}
