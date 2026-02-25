import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ImageUpload } from '@/components/ImageUpload';

vi.mock('sonner', () => ({ toast: { error: vi.fn() } }));

describe('ImageUpload', () => {
    const defaultProps = {
        files: [] as File[],
        setFiles: vi.fn(),
        imageUrl: '',
        setImageUrl: vi.fn(),
        urlLoading: false,
        setUrlLoading: vi.fn(),
        isDragging: false,
        setIsDragging: vi.fn(),
        disabled: false,
    };

    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it('renders upload label and URL input', () => {
        render(<ImageUpload {...defaultProps} />);
        expect(screen.getByText('Batch Upload Manuscripts')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Or paste image URL here...')).toBeInTheDocument();
    });

    it('shows "Click or drag images here" when no files', () => {
        render(<ImageUpload {...defaultProps} files={[]} />);
        expect(screen.getByText('Click or drag images here')).toBeInTheDocument();
    });

    it('shows file count when files selected', () => {
        const files = [new File(['data'], 'test.png', { type: 'image/png' })];
        render(<ImageUpload {...defaultProps} files={files} />);
        expect(screen.getByText('1 manuscripts selected')).toBeInTheDocument();
    });

    it('shows multiple files count', () => {
        const files = [
            new File(['data'], 'test1.png', { type: 'image/png' }),
            new File(['data'], 'test2.png', { type: 'image/png' }),
            new File(['data'], 'test3.png', { type: 'image/png' }),
        ];
        render(<ImageUpload {...defaultProps} files={files} />);
        expect(screen.getByText('3 manuscripts selected')).toBeInTheDocument();
    });

    it('shows file list with remove buttons', () => {
        const files = [
            new File(['data'], 'medieval.png', { type: 'image/png' }),
        ];
        render(<ImageUpload {...defaultProps} files={files} />);
        expect(screen.getByText('medieval.png')).toBeInTheDocument();
        expect(screen.getByText('×')).toBeInTheDocument();
    });

    it('removes file when × button clicked', () => {
        const files = [
            new File(['data'], 'file1.png', { type: 'image/png' }),
            new File(['data'], 'file2.png', { type: 'image/png' }),
        ];
        const setFiles = vi.fn();
        render(<ImageUpload {...defaultProps} files={files} setFiles={setFiles} />);
        const removeButtons = screen.getAllByText('×');
        fireEvent.click(removeButtons[0]);
        expect(setFiles).toHaveBeenCalled();
    });

    it('does not show remove buttons when disabled', () => {
        const files = [new File(['data'], 'test.png', { type: 'image/png' })];
        render(<ImageUpload {...defaultProps} files={files} disabled={true} />);
        expect(screen.queryByText('×')).not.toBeInTheDocument();
    });

    it('shows Load button', () => {
        render(<ImageUpload {...defaultProps} />);
        expect(screen.getByText('Load')).toBeInTheDocument();
    });

    it('disables Load button when imageUrl is empty', () => {
        render(<ImageUpload {...defaultProps} imageUrl="" />);
        expect(screen.getByText('Load')).toBeDisabled();
    });

    it('enables Load button when imageUrl has value', () => {
        render(<ImageUpload {...defaultProps} imageUrl="https://example.com/image.jpg" />);
        expect(screen.getByText('Load')).not.toBeDisabled();
    });

    it('shows "..." when urlLoading is true', () => {
        render(<ImageUpload {...defaultProps} imageUrl="https://example.com/image.jpg" urlLoading={true} />);
        expect(screen.getByText('...')).toBeInTheDocument();
    });

    it('calls setImageUrl when typing in URL input', async () => {
        const setImageUrl = vi.fn();
        const user = userEvent.setup();
        render(<ImageUpload {...defaultProps} setImageUrl={setImageUrl} />);
        const input = screen.getByPlaceholderText('Or paste image URL here...');
        await user.type(input, 'h');
        expect(setImageUrl).toHaveBeenCalled();
    });

    it('sets isDragging on drag over', () => {
        const setIsDragging = vi.fn();
        render(<ImageUpload {...defaultProps} setIsDragging={setIsDragging} />);
        const dropZone = screen.getByText('Click or drag images here').closest('label')!;
        fireEvent.dragOver(dropZone, { preventDefault: vi.fn() });
        expect(setIsDragging).toHaveBeenCalledWith(true);
    });

    it('clears isDragging on drag leave', () => {
        const setIsDragging = vi.fn();
        render(<ImageUpload {...defaultProps} setIsDragging={setIsDragging} />);
        const dropZone = screen.getByText('Click or drag images here').closest('label')!;
        fireEvent.dragLeave(dropZone, { preventDefault: vi.fn() });
        expect(setIsDragging).toHaveBeenCalledWith(false);
    });

    it('shows dragging text when isDragging', () => {
        render(<ImageUpload {...defaultProps} isDragging={true} />);
        expect(screen.getByText('Drop manuscripts here...')).toBeInTheDocument();
    });

    it('handles drop event and calls setFiles', () => {
        const setFiles = vi.fn();
        const setIsDragging = vi.fn();
        render(<ImageUpload {...defaultProps} setFiles={setFiles} setIsDragging={setIsDragging} />);
        const dropZone = screen.getByText('Click or drag images here').closest('label')!;

        const file = new File(['data'], 'drop.png', { type: 'image/png' });
        fireEvent.drop(dropZone, {
            preventDefault: vi.fn(),
            dataTransfer: { files: [file] },
        });
        expect(setIsDragging).toHaveBeenCalledWith(false);
        expect(setFiles).toHaveBeenCalled();
    });

    it('handles URL load with fetch', async () => {
        const setFiles = vi.fn();
        const setImageUrl = vi.fn();
        const setUrlLoading = vi.fn();
        const blob = new Blob(['image-data'], { type: 'image/png' });
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            blob: () => Promise.resolve(blob),
        } as Response);

        const user = userEvent.setup();
        render(<ImageUpload {...defaultProps} imageUrl="https://example.com/image.jpg" setFiles={setFiles} setImageUrl={setImageUrl} setUrlLoading={setUrlLoading} />);

        await user.click(screen.getByText('Load'));
        await waitFor(() => {
            expect(setFiles).toHaveBeenCalled();
        });
    });

    it('shows toast error when URL fetch fails', async () => {
        const { toast } = await import('sonner');
        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Network error'));
        const setUrlLoading = vi.fn();

        const user = userEvent.setup();
        render(<ImageUpload {...defaultProps} imageUrl="https://example.com/bad.jpg" setUrlLoading={setUrlLoading} />);

        await user.click(screen.getByText('Load'));
        await waitFor(() => {
            expect(toast.error).toHaveBeenCalledWith('Failed to fetch image from URL');
        });
    });
});
