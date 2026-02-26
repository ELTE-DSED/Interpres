import '@testing-library/jest-dom/vitest';
import React from 'react';
import { vi, afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';
(global as any).IS_REACT_ACT_ENVIRONMENT = true;
(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

afterEach(() => {
    cleanup();
});

// Mock navigator.clipboard for jsdom
Object.defineProperty(globalThis.navigator, 'clipboard', {
    value: {
        writeText: vi.fn().mockResolvedValue(undefined),
        readText: vi.fn().mockResolvedValue(''),
    },
    writable: true,
    configurable: true,
});

// Mock next/navigation
vi.mock('next/navigation', () => ({
    usePathname: vi.fn(() => '/'),
    useRouter: vi.fn(() => ({
        push: vi.fn(),
        replace: vi.fn(),
        back: vi.fn(),
        prefetch: vi.fn(),
    })),
    notFound: vi.fn(),
}));

// Mock next/image → plain <img>
vi.mock('next/image', () => ({
    default: (props: Record<string, unknown>) => {
        const { fill, priority, ...rest } = props;
        void fill;
        void priority;
        return React.createElement('img', rest);
    },
}));

// Mock next/link → plain <a>
vi.mock('next/link', () => ({
    default: ({ children, ...rest }: { children: React.ReactNode;[key: string]: unknown }) =>
        React.createElement('a', rest, children),
}));

// Mock sonner toast
vi.mock('sonner', () => ({
    toast: Object.assign(vi.fn(), {
        success: vi.fn(),
        error: vi.fn(),
        info: vi.fn(),
        warning: vi.fn(),
        promise: vi.fn(),
    }),
    Toaster: () => null,
}));
