"use client";

export default function Footer() {
    return (
        <footer
            className="mt-auto text-center text-sm italic relative overflow-hidden"
            style={{
                color: '#6b5a45',
                fontFamily: 'Cormorant Garamond, serif',
                padding: '2.5rem 1rem 1rem',
            }}
        >
            {/* Gold divider */}
            <div
                className="mx-auto mb-4"
                style={{
                    width: '100px',
                    height: '1px',
                    background: 'linear-gradient(to right, transparent, rgba(201, 162, 39, 0.35), transparent)',
                }}
            />
            <p style={{ fontSize: '12px', letterSpacing: '0.05em' }}>
                © Anno Domini MMXXVI Interpres. BSc Thesis Project.
            </p>
        </footer>
    );
}
