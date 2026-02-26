import { defineConfig } from 'vitest/config';
import path from 'path';

export default defineConfig({
    test: {
        environment: 'jsdom',
        setupFiles: ['./tests/setup.ts'],
        globals: true,
        css: false,
        include: ['tests/**/*.test.{ts,tsx}'],
        env: {
            NEXT_PUBLIC_API_URL: 'http://localhost:8000',
        },
    },
    define: {
        'global.IS_REACT_ACT_ENVIRONMENT': true,
        'globalThis.IS_REACT_ACT_ENVIRONMENT': true,
    },
    resolve: {
        alias: {
            '@': path.resolve(__dirname, '.'),
        },
    },
});
