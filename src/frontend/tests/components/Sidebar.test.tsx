import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { usePathname } from 'next/navigation';
import Sidebar from '@/components/Sidebar';

describe('Sidebar', () => {
    it('renders all 6 navigation items', () => {
        render(<Sidebar />);

        expect(screen.getByText('Scriptorium')).toBeInTheDocument();
        expect(screen.getByText('Jobs')).toBeInTheDocument();
        expect(screen.getByText('Library')).toBeInTheDocument();
        expect(screen.getByText('Archives')).toBeInTheDocument();
        expect(screen.getByText('Prompts')).toBeInTheDocument();
        expect(screen.getByText('API Keys')).toBeInTheDocument();
    });

    it('highlights the active route with specific styling', () => {
        vi.mocked(usePathname).mockReturnValue('/scriptorium');

        render(<Sidebar />);

        const scriptoriumLink = screen.getByText('Scriptorium').closest('a');
        expect(scriptoriumLink).toHaveClass('border-l-2');
    });

    it('all links point to correct hrefs', () => {
        render(<Sidebar />);

        const expectedRoutes = [
            { label: 'Scriptorium', href: '/scriptorium' },
            { label: 'Jobs', href: '/jobs' },
            { label: 'Library', href: '/library' },
            { label: 'Archives', href: '/history' },
            { label: 'Prompts', href: '/prompts' },
            { label: 'API Keys', href: '/settings/api-keys' },
        ];

        expectedRoutes.forEach(({ label, href }) => {
            const link = screen.getByText(label).closest('a');
            expect(link).toHaveAttribute('href', href);
        });
    });

    it('renders brand logo and title', () => {
        render(<Sidebar />);

        expect(screen.getByText('Interpres')).toBeInTheDocument();
        expect(screen.getByText('Medieval Latin OCR')).toBeInTheDocument();
    });
});
