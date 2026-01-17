'use client';

import Link from 'next/link';

export default function NotFound() {
    return (
        <div
            className="min-h-screen flex items-center justify-center p-6 relative overflow-hidden"
            style={{
                background: `
          linear-gradient(180deg, rgba(26, 21, 16, 0.92) 0%, rgba(26, 21, 16, 0.85) 50%, rgba(26, 21, 16, 0.92) 100%),
          url('/medieval-bg.png')
        `,
                backgroundSize: 'cover',
                backgroundPosition: 'center',
            }}
        >
            {/* Ornate corner decorations */}
            <div
                className="absolute top-0 left-0 w-48 h-48 opacity-20 pointer-events-none"
                style={{
                    background: 'radial-gradient(circle at top left, rgba(201, 162, 39, 0.4) 0%, transparent 70%)',
                }}
            />
            <div
                className="absolute top-0 right-0 w-48 h-48 opacity-20 pointer-events-none"
                style={{
                    background: 'radial-gradient(circle at top right, rgba(201, 162, 39, 0.4) 0%, transparent 70%)',
                }}
            />
            <div
                className="absolute bottom-0 left-0 w-48 h-48 opacity-20 pointer-events-none"
                style={{
                    background: 'radial-gradient(circle at bottom left, rgba(201, 162, 39, 0.4) 0%, transparent 70%)',
                }}
            />
            <div
                className="absolute bottom-0 right-0 w-48 h-48 opacity-20 pointer-events-none"
                style={{
                    background: 'radial-gradient(circle at bottom right, rgba(201, 162, 39, 0.4) 0%, transparent 70%)',
                }}
            />

            {/* Main content card */}
            <div
                className="relative text-center p-12 rounded-lg max-w-lg"
                style={{
                    background: 'rgba(61, 41, 20, 0.8)',
                    border: '2px solid rgba(201, 162, 39, 0.4)',
                    boxShadow: '0 0 60px rgba(201, 162, 39, 0.15), inset 0 0 30px rgba(0, 0, 0, 0.3)',
                }}
            >
                {/* Decorative top border */}
                <div
                    className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 w-32 h-1"
                    style={{
                        background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)',
                    }}
                />

                {/* 404 Number */}
                <h1
                    className="text-8xl md:text-9xl font-bold mb-4"
                    style={{
                        fontFamily: 'Cinzel, serif',
                        color: '#c9a227',
                        textShadow: '0 4px 20px rgba(201, 162, 39, 0.3), 0 0 40px rgba(201, 162, 39, 0.2)',
                    }}
                >
                    404
                </h1>

                {/* Medieval icon */}
                <div className="text-5xl mb-6 opacity-70">📜</div>

                {/* Title */}
                <h2
                    className="text-2xl md:text-3xl mb-4"
                    style={{
                        fontFamily: 'Cinzel, serif',
                        color: '#f5f0e6',
                        letterSpacing: '0.1em',
                    }}
                >
                    Page Not Found
                </h2>

                {/* Description */}
                <p
                    className="text-lg mb-8 leading-relaxed"
                    style={{
                        fontFamily: 'Cormorant Garamond, serif',
                        color: '#d4c5a9',
                    }}
                >
                    Alas, the manuscript thou seekest hath been lost to the ages,
                    or perhaps never existed in our sacred archives.
                </p>

                {/* Gold divider */}
                <div
                    className="w-24 mx-auto h-0.5 mb-8"
                    style={{
                        background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)',
                    }}
                />

                {/* Return button */}
                <Link
                    href="/scriptorium"
                    className="inline-block px-8 py-3 rounded-lg font-semibold transition-all duration-300 hover:scale-105"
                    style={{
                        fontFamily: 'Cinzel, serif',
                        letterSpacing: '0.1em',
                        background: 'linear-gradient(135deg, #722f37 0%, #8b3a42 50%, #722f37 100%)',
                        color: '#f5f0e6',
                        border: '1px solid rgba(201, 162, 39, 0.4)',
                        boxShadow: '0 4px 15px rgba(114, 47, 55, 0.4)',
                    }}
                >
                    ← Return to the Scriptorium
                </Link>

                {/* Decorative bottom border */}
                <div
                    className="absolute bottom-0 left-1/2 -translate-x-1/2 translate-y-1/2 w-32 h-1"
                    style={{
                        background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)',
                    }}
                />
            </div>

            {/* Subtle floating particles/dust effect */}
            <div className="absolute inset-0 pointer-events-none opacity-30">
                <div
                    className="absolute w-1 h-1 rounded-full animate-pulse"
                    style={{ background: '#c9a227', top: '20%', left: '15%' }}
                />
                <div
                    className="absolute w-1 h-1 rounded-full animate-pulse"
                    style={{ background: '#c9a227', top: '40%', right: '20%', animationDelay: '1s' }}
                />
                <div
                    className="absolute w-1 h-1 rounded-full animate-pulse"
                    style={{ background: '#c9a227', bottom: '30%', left: '25%', animationDelay: '2s' }}
                />
                <div
                    className="absolute w-1 h-1 rounded-full animate-pulse"
                    style={{ background: '#c9a227', bottom: '20%', right: '30%', animationDelay: '0.5s' }}
                />
            </div>
        </div>
    );
}
