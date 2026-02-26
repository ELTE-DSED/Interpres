import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ManuscriptCard from '@/components/ManuscriptCard';

// Mock sonner toast
vi.mock('sonner', () => ({ toast: { success: vi.fn() } }));

describe('ManuscriptCard', () => {
    const defaultProps = {
        id: 1,
        imageName: 'ancient_scroll.jpg',
        imagePath: 'images/ancient_scroll.jpg',
        ocrModel: 'paddleocr',
        correctionModel: null as string | null,
        ragModel: null as string | null,
        llmModel: 'gemini',
        llmResponse: 'This is a translated text from the medieval manuscript. It contains important historical information.',
        createdAt: '2024-01-15T10:30:00Z',
        isShared: false,
        shareId: null,
        onExpand: vi.fn(),
        onDelete: vi.fn(),
        onToggleShare: vi.fn(),
    };

    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('renders card with image, name and translation preview', () => {
        render(<ManuscriptCard {...defaultProps} />);
        expect(screen.getByText('ancient_scroll.jpg')).toBeInTheDocument();
        expect(screen.getByText(/This is a translated text/)).toBeInTheDocument();
    });

    it('renders placeholder when no imagePath', () => {
        render(<ManuscriptCard {...defaultProps} imagePath={null} />);
        // Should show the SVG placeholder (no img element)
        expect(screen.queryByRole('img')).not.toBeInTheDocument();
    });

    it('renders "Untitled Manuscript" when no imageName', () => {
        render(<ManuscriptCard {...defaultProps} imageName={null} />);
        expect(screen.getByText('Untitled Manuscript')).toBeInTheDocument();
    });

    it('renders "No translation available" when no llmResponse', () => {
        render(<ManuscriptCard {...defaultProps} llmResponse={null} />);
        expect(screen.getByText('No translation available')).toBeInTheDocument();
    });

    it('truncates long text', () => {
        const longText = 'A'.repeat(200);
        render(<ManuscriptCard {...defaultProps} llmResponse={longText} />);
        expect(screen.getByText(/\.\.\.$/)).toBeInTheDocument();
    });

    it('calls onExpand when card is clicked', async () => {
        const user = userEvent.setup();
        const onExpand = vi.fn();
        render(<ManuscriptCard {...defaultProps} onExpand={onExpand} />);
        const card = screen.getByText('ancient_scroll.jpg').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        expect(onExpand).toHaveBeenCalledWith(1);
    });

    it('calls onDelete when delete button is clicked', () => {
        const onDelete = vi.fn();
        render(<ManuscriptCard {...defaultProps} onDelete={onDelete} />);
        const deleteBtn = document.querySelector('button[class*="bg-red"]')!;
        fireEvent.click(deleteBtn);
        expect(onDelete).toHaveBeenCalledWith(1);
    });

    it('shows model badge with correct color for gemini', () => {
        render(<ManuscriptCard {...defaultProps} llmModel="gemini-flash" />);
        const badge = screen.getByText(/gemini-flash/);
        expect(badge.className).toContain('from-[#722f37]');
    });

    it('shows model badge with correct color for openai/gpt', () => {
        render(<ManuscriptCard {...defaultProps} llmModel="gpt-4" />);
        const badge = screen.getByText(/gpt-4/);
        expect(badge.className).toContain('from-emerald');
    });

    it('shows model badge with correct color for paddle as llm', () => {
        render(<ManuscriptCard {...defaultProps} ocrModel={null} llmModel="paddleocr" />);
        const badge = screen.getByText(/paddleocr/);
        expect(badge.className).toContain('from-orange');
    });

    it('shows default badge color for unknown model', () => {
        render(<ManuscriptCard {...defaultProps} llmModel="custom-model" />);
        const badge = screen.getByText(/custom-model/);
        expect(badge.className).toContain('bg-[var(--deep-brown)]');
    });

    it('does not show llm model badge when llmModel is null', () => {
        render(<ManuscriptCard {...defaultProps} llmModel={null} />);
        expect(screen.queryByText(/LLM:/)).not.toBeInTheDocument();
    });

    it('shows sharing toggle when onToggleShare is provided', () => {
        render(<ManuscriptCard {...defaultProps} onToggleShare={vi.fn()} isShared={false} />);
        expect(screen.getByText('Private')).toBeInTheDocument();
    });

    it('shows "Public" when isShared is true', () => {
        render(<ManuscriptCard {...defaultProps} onToggleShare={vi.fn()} isShared={true} shareId="abc123" />);
        expect(screen.getByText('Public')).toBeInTheDocument();
    });

    it('calls onToggleShare when toggle button is clicked', () => {
        const onToggleShare = vi.fn();
        render(<ManuscriptCard {...defaultProps} onToggleShare={onToggleShare} isShared={false} />);
        // Find the toggle button (the rounded button in the sharing section)
        const toggleBtns = document.querySelectorAll('button[class*="rounded-full"]');
        const toggleBtn = Array.from(toggleBtns).find(b => b.closest('div[class*="border-t"]'));
        expect(toggleBtn).toBeDefined();
        fireEvent.click(toggleBtn!);
        expect(onToggleShare).toHaveBeenCalledWith(1, false);
    });

    it('shows "Copy Link" button when shared and has shareId', () => {
        render(<ManuscriptCard {...defaultProps} onToggleShare={vi.fn()} isShared={true} shareId="abc123" />);
        expect(screen.getByText('Copy Link')).toBeInTheDocument();
    });

    it('does not show sharing section when onToggleShare is not provided', () => {
        render(<ManuscriptCard {...defaultProps} onToggleShare={undefined} />);
        expect(screen.queryByText('Private')).not.toBeInTheDocument();
        expect(screen.queryByText('Public')).not.toBeInTheDocument();
    });

    it('shows "View" text', () => {
        render(<ManuscriptCard {...defaultProps} />);
        expect(screen.getByText('View')).toBeInTheDocument();
    });

    it('formats date correctly', () => {
        render(<ManuscriptCard {...defaultProps} createdAt="2024-01-15T10:30:00Z" />);
        // The formatDate function should produce a readable date
        expect(screen.getByText(/Jan|2024/)).toBeInTheDocument();
    });

    it('changes hover state on mouse enter and leave', () => {
        render(<ManuscriptCard {...defaultProps} />);
        const card = screen.getByText('ancient_scroll.jpg').closest('div[class*="group"]')!;

        expect(card.className).toContain('shadow-lg');

        fireEvent.mouseEnter(card);
        expect(card.className).toContain('shadow-xl');

        fireEvent.mouseLeave(card);
        expect(card.className).toContain('shadow-lg');
    });

    it('stops click propagation in the sharing footer', () => {
        const onExpand = vi.fn();
        render(<ManuscriptCard {...defaultProps} onExpand={onExpand} onToggleShare={vi.fn()} isShared={true} shareId="abc123" />);

        const footerText = screen.getByText('Public');
        const footer = footerText.closest('div[class*="border-t"]')!;

        fireEvent.click(footer);

        // Assert onExpand was not called due to e.stopPropagation()
        expect(onExpand).not.toHaveBeenCalled();
    });

    it('copies share link and shows toast when Copy Link is clicked', async () => {
        const user = userEvent.setup();
        const { toast } = await import('sonner');

        Object.defineProperty(navigator, 'clipboard', {
            value: { writeText: vi.fn().mockImplementation(() => Promise.resolve()) },
            configurable: true,
        });

        render(<ManuscriptCard {...defaultProps} onToggleShare={vi.fn()} isShared={true} shareId="abc123" />);

        const copyBtn = screen.getByText('Copy Link').closest('button')!;
        await user.click(copyBtn);

        expect(navigator.clipboard.writeText).toHaveBeenCalledWith(`${window.location.origin}/share/abc123`);
        expect(toast.success).toHaveBeenCalledWith("Link copied to clipboard!");
    });
});
