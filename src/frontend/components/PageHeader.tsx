import React from 'react';

interface PageHeaderProps {
    title: string;
}

export default function PageHeader({ title }: PageHeaderProps) {
    return (
        <div
            className="inline-flex items-center gap-2 px-5 py-2 rounded-sm mb-4"
            style={{
                background: 'rgba(61, 41, 20, 0.6)',
                border: '1px solid rgba(201, 162, 39, 0.3)',
            }}
        >
            <span style={{ color: '#c9a227' }}>✦</span>
            <span className="text-sm uppercase" style={{ color: '#c9a227', fontFamily: 'Cinzel, serif', letterSpacing: '0.1em' }}>
                {title}
            </span>
            <span style={{ color: '#c9a227' }}>✦</span>
        </div>
    );
}
