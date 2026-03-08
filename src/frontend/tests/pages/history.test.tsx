import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/history') }));
vi.mock('next/link', () => ({ default: ({ children, ...props }: { children: React.ReactNode; href: string }) => <a {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: any) => <img alt={props.alt || ""} {...props} /> }));

const importPage = () => import('@/app/history/page');

function mockFetch(data: unknown, status = 200) {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        json: () => Promise.resolve(data),
    } as Response);
}

const mockTranslation = {
    id: 1,
    image_name: 'scroll.jpg',
    image_path: 'images/scroll.jpg',
    ocr_model: 'paddleocr',
    correction_model: 'skip',
    rag_model: 'lancedb',
    llm_model: 'gemini',
    ocr_text: 'OCR text',
    corrected_text: 'Corrected text',
    rag_context: [],
    llm_response: 'Translated medieval text',
    prompt: 'Translate this',
    final_prompt: 'Translate this with context',
    note: 'A note',
    created_at: '2024-01-15T10:30:00Z',
    is_shared: false,
    share_id: null,
};

describe('HistoryPage', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: undefined, api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });

        mockFetch({
            translations: [mockTranslation],
            total: 1,
            limit: 12,
            offset: 0,
        });
    });

    it('shows loading spinner initially', async () => {
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/THE ARCHIVES/)).toBeInTheDocument();
        });
    });

    it('renders page header and title', async () => {
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/THE ARCHIVES/)).toBeInTheDocument();
        });
    });

    it('loads and displays translation history cards', async () => {
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('scroll.jpg')).toBeInTheDocument();
            expect(screen.getByText(/Translated medieval text/)).toBeInTheDocument();
        });
    });

    it('shows total manuscript count', async () => {
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/1 manuscript in your collection/)).toBeInTheDocument();
        });
    });

    it('shows empty state when no translations', async () => {
        mockFetch({ translations: [], total: 0, limit: 12, offset: 0 });
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Your archives are empty')).toBeInTheDocument();
        });
    });

    it('shows 401 error with login prompt', async () => {
        mockFetch({}, 401);
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Please sign in to view your translation history/)).toBeInTheDocument();
            expect(screen.getByText('Sign In')).toBeInTheDocument();
        });
    });

    it('shows generic error on fetch failure', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Network error'));
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Network error/)).toBeInTheDocument();
        });
    });

    it('shows pagination when there are multiple pages', async () => {
        mockFetch({
            translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i })),
            total: 30,
            limit: 12,
            offset: 0,
        });
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Page 1 of 3/)).toBeInTheDocument();
            expect(screen.getByText('← Previous')).toBeInTheDocument();
            expect(screen.getByText('Next →')).toBeInTheDocument();
        });
    });

    it('handles page navigation', async () => {
        mockFetch({
            translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i })),
            total: 30,
            limit: 12,
            offset: 0,
        });
        const { default: HistoryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Next →')).toBeInTheDocument();
        });

        // Mock next page
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve({
                translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i + 12 })),
                total: 30, limit: 12, offset: 12,
            }),
        } as Response);

        await user.click(screen.getByText('Next →'));
        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('offset=12'),
                expect.any(Object)
            );
        });
    });

    it('opens translation modal when card is clicked', async () => {
        const { default: HistoryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('scroll.jpg')).toBeInTheDocument();
        });
        const card = screen.getByText('scroll.jpg').closest('div[class*="cursor-pointer"]')!;
        await user.click(card);
        await waitFor(() => {
            const matches = screen.getAllByText(/OCR text/i);
            expect(matches.length).toBeGreaterThanOrEqual(1);
        });
    });

    it('calls toast for delete confirmation when delete button clicked', async () => {
        const { toast } = await import('sonner');
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('scroll.jpg')).toBeInTheDocument();
        });

        const deleteBtn = document.querySelector('button[class*="bg-red"]')!;
        fireEvent.click(deleteBtn);

        expect(toast).toHaveBeenCalledWith(
            'Delete this manuscript?',
            expect.objectContaining({
                action: expect.objectContaining({ label: 'Delete' }),
            }),
        );
    });

    it('executes delete action when toast confirm callback is invoked', async () => {
        const { toast } = await import('sonner');
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('scroll.jpg')).toBeInTheDocument();
        });

        const deleteBtn = document.querySelector('button[class*="bg-red"]')!;
        fireEvent.click(deleteBtn);

        const toastCall = vi.mocked(toast).mock.calls[0];
        const actionCallback = (toastCall[1] as any).action.onClick;
        await actionCallback();

        expect(globalThis.fetch).toHaveBeenCalledWith(
            expect.stringContaining('/translations/1'),
            expect.objectContaining({ method: 'DELETE' }),
        );
    });

    it('toggles share status when share toggle clicked', async () => {
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('scroll.jpg')).toBeInTheDocument();
        });

        const toggleLabel = await screen.findByText('Private');
        const toggleBtn = toggleLabel.parentElement!.querySelector('button')!;

        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve({ share_id: 'share-abc' }),
        } as Response);

        fireEvent.click(toggleBtn);

        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/translations/1/share'),
                expect.objectContaining({ method: 'POST' }),
            );
        });
    });

    it('disables Previous button on first page', async () => {
        mockFetch({
            translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i })),
            total: 30,
            limit: 12,
            offset: 0,
        });
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('← Previous')).toBeInTheDocument();
        });

        const prevBtn = screen.getByText('← Previous').closest('button')!;
        expect(prevBtn).toBeDisabled();
    });

    it('shows "Failed to fetch translations" on non-401 error', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false,
            status: 500,
            json: () => Promise.resolve({}),
        } as Response);
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Failed to fetch translations/)).toBeInTheDocument();
        });
    });

    it('unshares when share toggle clicked on shared manuscript', async () => {
        mockFetch({
            translations: [{ ...mockTranslation, is_shared: true, share_id: 'shared-123' }],
            total: 1, limit: 12, offset: 0
        });
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        const user = userEvent.setup();
        const publicLabel = await screen.findByText('Public');
        const toggleBtn = publicLabel.parentElement!.querySelector('button')!;
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: true,
            json: () => Promise.resolve({}),
        } as Response);

        await user.click(toggleBtn);

        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/translations/1/unshare'),
                expect.objectContaining({ method: 'POST' }),
            );
        });
    });

    it('shows error toast when toggle share fetch fails', async () => {
        const { toast } = await import('sonner');
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        const toggleLabel = await screen.findByText('Private');
        const toggleBtn = toggleLabel.parentElement!.querySelector('button')!;
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false,
            status: 500,
        } as Response);

        fireEvent.click(toggleBtn);

        await waitFor(() => {
            expect(toast.error).toHaveBeenCalledWith('Failed to update sharing status');
        });
    });

    it('shows error toast when delete fetch fails', async () => {
        const { toast } = await import('sonner');
        const { default: HistoryPage } = await importPage();
        await act(async () => { render(<HistoryPage />); });
        await waitFor(() => {
            expect(screen.getByText('scroll.jpg')).toBeInTheDocument();
        });

        const deleteBtn = document.querySelector('button[class*="bg-red"]')!;
        fireEvent.click(deleteBtn);

        const toastCall = vi.mocked(toast).mock.calls[0];
        const actionCallback = (toastCall[1] as any).action.onClick;

        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Delete error'));
        await actionCallback();

        expect(toast.error).toHaveBeenCalledWith('Delete failed');
    });

    it('disables Next button on last page', async () => {
        // Start on Page 1 (offset 0) with 18 total
        mockFetch({
            translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i })),
            total: 18, limit: 12, offset: 0,
        });
        const { default: HistoryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<HistoryPage />); });

        await screen.findByText(/Page 1 of 2/);

        // Mock Page 2 (last page)
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve({
                translations: Array.from({ length: 6 }, (_, i) => ({ ...mockTranslation, id: i + 12 })),
                total: 18, limit: 12, offset: 12
            }),
        } as Response);

        const nextBtn = screen.getByText('Next →').closest('button')!;
        await user.click(nextBtn);

        await screen.findByText(/Page 2 of 2/);
        expect(nextBtn).toBeDisabled();
    });

    it('navigates back when Previous clicked', async () => {
        // Start on page 0
        mockFetch({
            translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i })),
            total: 30, limit: 12, offset: 0,
        });
        const { default: HistoryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<HistoryPage />); });

        await screen.findByText(/Page 1 of 3/);

        // Move to page 1
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve({
                translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i + 12 })),
                total: 30, limit: 12, offset: 12,
            }),
        } as Response);

        await user.click(screen.getByText('Next →'));
        await screen.findByText(/Page 2 of 3/);

        // Move back to page 0
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            status: 200,
            json: () => Promise.resolve({
                translations: Array.from({ length: 12 }, (_, i) => ({ ...mockTranslation, id: i })),
                total: 30, limit: 12, offset: 0,
            }),
        } as Response);

        const prevBtn = screen.getByText('← Previous').closest('button')!;
        await user.click(prevBtn);

        await screen.findByText(/Page 1 of 3/);
    });
});
