import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TranslationView } from '@/components/TranslationModal';
import TranslationModal from '@/components/TranslationModal';

const mockTranslation = {
    id: 1,
    image_name: 'folio_12r.jpg',
    image_path: '/uploads/folio_12r.jpg',
    ocr_model: 'trocr',
    correction_model: 'gemini-correction',
    llm_model: 'gemini-2.0-flash',
    ocr_text: 'Incipit liber primus de rebus gestis',
    corrected_text: 'Incipit liber primus de rebus gestis',
    rag_context: ['Historical context: 12th century monastery records'],
    llm_response: '## Translation\n\nHere begins the first book about deeds accomplished.',
    prompt: 'Translate this medieval Latin text',
    final_prompt: 'You are a medieval Latin expert...',
    note: 'This is a 12th century manuscript from the Benedictine order.',
    created_at: '2026-01-15T10:00:00Z',
};

describe('TranslationView', () => {
    it('renders translation content and note', () => {
        render(<TranslationView translation={mockTranslation} />);

        expect(screen.getByText(/first book about deeds accomplished/)).toBeInTheDocument();
        expect(screen.getByText(/Benedictine order/)).toBeInTheDocument();
    });

    it('renders image thumbnail with backend URL', () => {
        render(<TranslationView translation={mockTranslation} />);

        const img = screen.getByRole('img');
        expect(img).toHaveAttribute('src', expect.stringContaining('folio_12r.jpg'));
    });

    it('handles empty fields gracefully', () => {
        const emptyTranslation = {
            ...mockTranslation,
            ocr_text: null,
            corrected_text: null,
            rag_context: [],
            llm_response: null,
            note: null,
        };

        const { container } = render(<TranslationView translation={emptyTranslation} />);
        expect(container).toBeTruthy();
    });

    it('formats date correctly', () => {
        render(<TranslationView translation={mockTranslation} />);

        expect(screen.getByText(/January 15, 2026/i)).toBeInTheDocument();
    });
});

describe('TranslationModal', () => {
    it('renders close button in modal mode (SVG X icon)', () => {
        const onClose = vi.fn();
        const { container } = render(<TranslationModal translation={mockTranslation} onClose={onClose} />);

        // Close button is inside the modal with an SVG path M6 18L18 6M6 6l12 12
        const buttons = container.querySelectorAll('button');
        // There should be at least one button (the close button)
        expect(buttons.length).toBeGreaterThan(0);
    });

    it('calls onClose when close button clicked', async () => {
        const onClose = vi.fn();
        const user = userEvent.setup();

        const { container } = render(<TranslationModal translation={mockTranslation} onClose={onClose} />);

        // The close button has an SVG with the X path
        const buttons = container.querySelectorAll('button');
        const closeBtn = buttons[0];
        await user.click(closeBtn);

        expect(onClose).toHaveBeenCalled();
    });

    it('calls onClose when Escape key pressed', async () => {
        const onClose = vi.fn();
        const user = userEvent.setup();

        render(<TranslationModal translation={mockTranslation} onClose={onClose} />);

        await user.keyboard('{Escape}');
        expect(onClose).toHaveBeenCalled();
    });

    it('does not render when translation is null', () => {
        const { container } = render(<TranslationModal translation={null} onClose={vi.fn()} />);

        expect(container.querySelector('.fixed')).not.toBeInTheDocument();
    });
});
