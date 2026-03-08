import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/prompts') }));
vi.mock('next/link', () => ({ default: ({ children, ...props }: { children: React.ReactNode; href: string }) => <a {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: any) => <img alt={props.alt || ""} {...props} /> }));

const importPage = () => import('@/app/prompts/page');

function mockFetch(data: unknown, status = 200) {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        json: () => Promise.resolve(data),
    } as Response);
}

const mockPrompt = {
    id: 1,
    title: 'My Translation Prompt',
    content: 'Translate this medieval Latin text into English.',
    created_at: '2024-01-15T10:30:00Z',
};

describe('PromptsPage', () => {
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

        mockFetch({ prompts: [mockPrompt] });
    });

    it('renders page title', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText('PROMPT LIBRARY')).toBeInTheDocument();
        });
    });

    it('loads and displays prompts', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText('My Translation Prompt')).toBeInTheDocument();
            expect(screen.getByText(/Translate this medieval Latin/)).toBeInTheDocument();
        });
    });

    it('shows "New Prompt" link', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText('New Prompt')).toBeInTheDocument();
        });
    });

    it('shows empty state when no prompts', async () => {
        mockFetch({ prompts: [] });
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText('No prompts yet')).toBeInTheDocument();
            expect(screen.getByText(/Create reusable prompt templates/)).toBeInTheDocument();
        });
    });

    it('shows 401 error with login button', async () => {
        mockFetch({}, 401);
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText(/Please sign in to manage your prompts/)).toBeInTheDocument();
            expect(screen.getByText('Sign In')).toBeInTheDocument();
        });
    });

    it('shows generic error on fetch failure', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Network error'));
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText(/Network error/)).toBeInTheDocument();
        });
    });

    it('formats date on prompt cards', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText(/Jan|2024/)).toBeInTheDocument();
        });
    });

    it('shows subtitle text', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText(/Saved templates for manuscript transcription/)).toBeInTheDocument();
        });
    });

    it('shows Edit link for each prompt', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            const editLinks = screen.getAllByText('Edit');
            expect(editLinks.length).toBeGreaterThan(0);
        });
    });

    it('calls toast for delete confirmation when delete button clicked', async () => {
        const { toast } = await import('sonner');
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText('My Translation Prompt')).toBeInTheDocument();
        });

        // Find the delete button (red text button with trash icon)
        const deleteBtn = document.querySelector('button[class*="text-red"]')!;
        fireEvent.click(deleteBtn);

        expect(toast).toHaveBeenCalledWith(
            'Delete this prompt?',
            expect.objectContaining({
                action: expect.objectContaining({ label: 'Delete' }),
            }),
        );
    });

    it('executes delete action when toast callback invoked', async () => {
        const { toast } = await import('sonner');
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText('My Translation Prompt')).toBeInTheDocument();
        });

        const deleteBtn = document.querySelector('button[class*="text-red"]')!;
        fireEvent.click(deleteBtn);

        // Invoke the action callback
        const toastCall = vi.mocked(toast).mock.calls[0];
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const actionCallback = (toastCall[1] as any).action.onClick;
        await actionCallback();

        expect(globalThis.fetch).toHaveBeenCalledWith(
            expect.stringContaining('/prompts/1'),
            expect.objectContaining({ method: 'DELETE' }),
        );
    });

    it('shows non-401 error when fetch returns 500', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false, status: 500,
            json: () => Promise.resolve({}),
        } as Response);
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            expect(screen.getByText(/Failed to fetch prompts/)).toBeInTheDocument();
        });
    });

    it('shows delete button visible for prompt cards', async () => {
        const { default: PromptsPage } = await importPage();
        render(<PromptsPage />);
        await waitFor(() => {
            const deleteBtns = document.querySelectorAll('button[class*="text-red"]');
            expect(deleteBtns.length).toBeGreaterThan(0);
        });
    });
});
