import React from 'react';

interface PipelineStageProps {
    title: string;
    status: 'idle' | 'running' | 'completed' | 'error';
    output?: string | string[];
    stepNumber: number;
}

export default function PipelineStage({ title, status, output, stepNumber }: PipelineStageProps) {
    const getStatusConfig = () => {
        switch (status) {
            case 'idle':
                return {
                    borderColor: 'rgba(201, 162, 39, 0.2)',
                    bgColor: 'rgba(61, 41, 20, 0.6)',
                    badgeBg: 'rgba(139, 115, 85, 0.3)',
                    badgeColor: '#8b7355',
                    icon: '○',
                };
            case 'running':
                return {
                    borderColor: 'rgba(201, 162, 39, 0.5)',
                    bgColor: 'rgba(114, 47, 55, 0.2)',
                    badgeBg: 'rgba(201, 162, 39, 0.2)',
                    badgeColor: '#c9a227',
                    icon: '◐',
                    animate: true,
                };
            case 'completed':
                return {
                    borderColor: 'rgba(201, 162, 39, 0.4)',
                    bgColor: 'rgba(61, 41, 20, 0.8)',
                    badgeBg: 'rgba(34, 139, 34, 0.2)',
                    badgeColor: '#6b8e23',
                    icon: '●',
                };
            case 'error':
                return {
                    borderColor: 'rgba(114, 47, 55, 0.5)',
                    bgColor: 'rgba(114, 47, 55, 0.2)',
                    badgeBg: 'rgba(114, 47, 55, 0.3)',
                    badgeColor: '#722f37',
                    icon: '✕',
                };
        }
    };

    const config = getStatusConfig();

    const renderOutput = () => {
        if (!output) {
            return (
                <div className="flex items-center justify-center h-full">
                    <span className="text-sm italic" style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                        Awaiting thy command...
                    </span>
                </div>
            );
        }
        if (Array.isArray(output)) {
            return (
                <ul className="space-y-2">
                    {output.map((item, idx) => (
                        <li key={idx} className="flex items-start gap-2 text-sm" style={{ color: '#d4c5a9', fontFamily: 'Cormorant Garamond, serif' }}>
                            <span style={{ color: '#c9a227' }}>❧</span>
                            <span>{item}</span>
                        </li>
                    ))}
                </ul>
            );
        }
        return (
            <p className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: '#d4c5a9', fontFamily: 'Cormorant Garamond, serif' }}>
                {output}
            </p>
        );
    };

    // Roman numerals for step numbers
    const romanNumerals = ['I', 'II', 'III', 'IV', 'V', 'VI'];

    return (
        <div
            className="rounded-lg overflow-hidden transition-all duration-300"
            style={{
                background: config.bgColor,
                border: `1px solid ${config.borderColor}`,
                boxShadow: config.animate ? '0 0 20px rgba(201, 162, 39, 0.2)' : '0 4px 15px rgba(0, 0, 0, 0.3)',
            }}
        >
            {/* Header */}
            <div
                className="flex items-center justify-between px-4 py-3"
                style={{ borderBottom: '1px solid rgba(201, 162, 39, 0.2)' }}
            >
                <div className="flex items-center gap-3">
                    <div
                        className="w-8 h-8 rounded flex items-center justify-center text-sm font-bold"
                        style={{
                            background: 'linear-gradient(135deg, #722f37 0%, #8b3a42 100%)',
                            color: '#f5f0e6',
                            fontFamily: 'Cinzel, serif',
                            border: '1px solid rgba(201, 162, 39, 0.3)',
                        }}
                    >
                        {romanNumerals[stepNumber - 1] || stepNumber}
                    </div>
                    <h3 className="text-base font-semibold" style={{ fontFamily: 'Cinzel, serif', color: '#f5f0e6' }}>
                        {title}
                    </h3>
                </div>
                <span
                    className="px-3 py-1 rounded text-xs font-medium uppercase tracking-wide"
                    style={{
                        background: config.badgeBg,
                        color: config.badgeColor,
                        fontFamily: 'Cinzel, serif',
                        letterSpacing: '0.1em',
                    }}
                >
                    {config.icon} {status}
                </span>
            </div>

            {/* Content */}
            <div
                className="p-4 min-h-[80px] max-h-[150px] overflow-auto"
                style={{ background: 'rgba(26, 21, 16, 0.4)' }}
            >
                {renderOutput()}
            </div>

            <style jsx>{`
        @keyframes pulse {
          0%, 100% { box-shadow: 0 0 15px rgba(201, 162, 39, 0.2); }
          50% { box-shadow: 0 0 30px rgba(201, 162, 39, 0.4); }
        }
      `}</style>
        </div>
    );
}
