"use client";

import React from 'react';

interface SelectDropdownProps {
    label: string;
    value: string;
    onChange: (v: string) => void;
    options: { id: string; name: string }[];
    icon: string;
    disabled?: boolean;
}

export const SelectDropdown: React.FC<SelectDropdownProps> = ({
    label,
    value,
    onChange,
    options,
    icon,
    disabled,
}) => {
    const id = label.toLowerCase().replace(/\s+/g, '-');
    return (
        <div className="mb-4">
            <label htmlFor={id} className="flex items-center gap-2 mb-2 text-sm font-medium" style={{ color: '#c9a227', fontFamily: 'Cinzel, serif' }}>
                <span>{icon}</span> {label}
            </label>
            <select
                id={id}
                value={value}
                onChange={(e) => onChange(e.target.value)}
                disabled={disabled}
                className={`w-full px-4 py-3 rounded-lg text-sm focus:outline-none appearance-none ${disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`}
                style={{
                    background: 'rgba(61, 41, 20, 0.8)',
                    border: '1px solid rgba(201, 162, 39, 0.4)',
                    color: '#f5f0e6',
                    fontFamily: 'Cormorant Garamond, serif',
                    backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%23c9a227'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E")`,
                    backgroundRepeat: 'no-repeat',
                    backgroundPosition: 'right 12px center',
                    backgroundSize: '20px',
                }}
            >
                {options.map(opt => (
                    <option key={opt.id} value={opt.id} style={{ background: '#3d2914' }}>
                        {opt.name}
                    </option>
                ))}
            </select>
        </div>
    );
};

interface ModelVariantInputProps {
    label: string;
    value: string;
    onChange: (v: string) => void;
    placeholder: string;
    defaultValue?: string;
    disabled?: boolean;
}

export const ModelVariantInput: React.FC<ModelVariantInputProps> = ({
    label,
    value,
    onChange,
    placeholder,
    defaultValue,
    disabled,
}) => {
    const id = label.toLowerCase().replace(/\s+/g, '-');
    return (
        <div className="mb-4 ml-4 pl-4" style={{ borderLeft: '2px solid rgba(201, 162, 39, 0.3)' }}>
            <label htmlFor={id} className="flex items-center gap-2 mb-2 text-xs font-medium" style={{ color: '#8b7355', fontFamily: 'Cinzel, serif' }}>
                {label}
                {defaultValue && (
                    <span className="text-xs" style={{ color: '#6b5a45' }}>
                        (default: {defaultValue})
                    </span>
                )}
            </label>
            <input
                id={id}
                type="text"
                value={value}
                onChange={(e) => onChange(e.target.value)}
                placeholder={placeholder}
                disabled={disabled}
                className={`w-full px-3 py-2 rounded-lg text-sm focus:outline-none ${disabled ? 'cursor-not-allowed opacity-60' : ''}`}
                style={{
                    background: 'rgba(26, 21, 16, 0.6)',
                    border: '1px solid rgba(201, 162, 39, 0.3)',
                    color: '#f5f0e6',
                    fontFamily: 'Cormorant Garamond, serif',
                }}
            />
        </div>
    );
};

interface SubModelSelectProps {
    label: string;
    value: string;
    onChange: (v: string) => void;
    options: { id: string; name: string }[];
    disabled?: boolean;
}

export const SubModelSelect: React.FC<SubModelSelectProps> = ({
    label,
    value,
    onChange,
    options,
    disabled,
}) => {
    const id = label.toLowerCase().replace(/\s+/g, '-');
    return (
        <div className="mb-4 ml-4 pl-4" style={{ borderLeft: '2px solid rgba(201, 162, 39, 0.3)' }}>
            <label htmlFor={id} className="flex items-center gap-2 mb-2 text-xs font-medium" style={{ color: '#8b7355', fontFamily: 'Cinzel, serif' }}>
                {label}
            </label>
            <select
                id={id}
                value={value}
                onChange={(e) => onChange(e.target.value)}
                disabled={disabled}
                className={`w-full px-3 py-2 rounded-lg text-sm focus:outline-none appearance-none ${disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`}
                style={{
                    background: 'rgba(26, 21, 16, 0.6)',
                    border: '1px solid rgba(201, 162, 39, 0.3)',
                    color: '#f5f0e6',
                    fontFamily: 'Cormorant Garamond, serif',
                    backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%23c9a227'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E")`,
                    backgroundRepeat: 'no-repeat',
                    backgroundPosition: 'right 8px center',
                    backgroundSize: '16px',
                }}
            >
                {options.map(opt => (
                    <option key={opt.id} value={opt.id} style={{ background: '#3d2914' }}>
                        {opt.name}
                    </option>
                ))}
            </select>
        </div>
    );
};
