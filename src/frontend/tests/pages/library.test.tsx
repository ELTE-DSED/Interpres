import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/library') }));
vi.mock('next/link', () => ({ default: ({ children, ...props }: { children: React.ReactNode; href: string }) => <a {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: any) => <img alt={props.alt || ""} {...props} /> }));

const importPage = () => import('@/app/library/page');

function mockFetch(data: unknown, status = 200) {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        json: () => Promise.resolve(data),
    } as Response);
}

const mockCollections = [
    {
        id: 'c1',
        name: 'Global Latin Texts',
        description: 'Shared collection of Latin manuscripts',
        scope: 'global',
        is_enabled: true,
        document_count: 42,
        created_at: '2024-01-01T00:00:00Z',
        collection_key: 'global_latin',
    },
    {
        id: 'c2',
        name: 'My Private Research',
        description: 'Personal research documents',
        scope: 'private',
        is_enabled: false,
        document_count: 7,
        created_at: '2024-02-01T00:00:00Z',
        collection_key: 'private_research',
    },
];

describe('LibraryPage', () => {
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
        mockFetch(mockCollections);
    });

    it('renders page title', async () => {
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('KNOWLEDGE LIBRARY')).toBeInTheDocument();
        });
    });

    it('loads and displays collections', async () => {
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Global Latin Texts')).toBeInTheDocument();
            expect(screen.getByText('My Private Research')).toBeInTheDocument();
        });
    });

    it('shows global badge for global collections', async () => {
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Global')).toBeInTheDocument();
        });
    });

    it('shows private badge for private collections', async () => {
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Private')).toBeInTheDocument();
        });
    });

    it('shows document count only for private collections', async () => {
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.queryByText('42 Documents')).not.toBeInTheDocument();
            expect(screen.getByText('7 Documents')).toBeInTheDocument();
        });
    });

    it('shows description or fallback', async () => {
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Shared collection of Latin manuscripts')).toBeInTheDocument();
        });
    });

    it('shows unauthenticated user sees login prompt', async () => {
        mockFetch({}, 401);
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Please sign in to manage your knowledge library/)).toBeInTheDocument();
            expect(screen.getByText('Sign In')).toBeInTheDocument();
        });
    });

    it('shows generic error on fetch failure', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Network failure'));
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Network failure/)).toBeInTheDocument();
        });
    });

    it('opens create modal and submits collection', async () => {
        const { default: LibraryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<LibraryPage />); });

        // Wait for collections to load
        await waitFor(() => {
            expect(screen.getByText('Global Latin Texts')).toBeInTheDocument();
        });

        // Open modal
        await user.click(screen.getByText('New Collection'));
        expect(screen.getByText('Create Collection')).toBeInTheDocument();

        // Fill form
        const nameInput = screen.getByPlaceholderText('e.g. My Medieval Texts');
        await user.type(nameInput, 'Test Collection');

        const descInput = screen.getByPlaceholderText('Describe the contents...');
        await user.type(descInput, 'A test collection');

        // Submit
        const createBtn = screen.getByText('Create');
        await user.click(createBtn);

        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/api/collections/'),
                expect.objectContaining({ method: 'POST' }),
            );
        });
    });

    it('closes modal on Cancel', async () => {
        const { default: LibraryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Global Latin Texts')).toBeInTheDocument();
        });

        await user.click(screen.getByText('New Collection'));
        expect(screen.getByText('Create Collection')).toBeInTheDocument();

        await user.click(screen.getByText('Cancel'));
        await waitFor(() => {
            expect(screen.queryByPlaceholderText('e.g. My Medieval Texts')).not.toBeInTheDocument();
        });
    });

    it('toggles collection enabled state', async () => {
        const { default: LibraryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Global Latin Texts')).toBeInTheDocument();
        });

        // Find toggle buttons (they have title "Enable/Disable Collection")
        const toggleBtns = screen.getAllByTitle(/able Collection/i);
        expect(toggleBtns.length).toBeGreaterThan(0);
        await user.click(toggleBtns[0]);

        // Should call fetch with PATCH
        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/api/collections/'),
                expect.objectContaining({ method: 'PATCH' }),
            );
        });
    });

    it('shows "No description provided." for collection without description', async () => {
        mockFetch([{ ...mockCollections[1], description: null }]);
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('No description provided.')).toBeInTheDocument();
        });
    });

    it('calls toast for delete confirmation when delete button clicked', async () => {
        const { toast } = await import('sonner');
        // Use only private collections so delete button exists
        mockFetch([mockCollections[1]]);
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('My Private Research')).toBeInTheDocument();
        });

        // Private collection has red hover delete button
        const deleteBtns = document.querySelectorAll('button[class*="hover:text-red"]');
        expect(deleteBtns.length).toBeGreaterThan(0);
        fireEvent.click(deleteBtns[0]);

        expect(toast).toHaveBeenCalledWith(
            'Delete this collection?',
            expect.objectContaining({
                action: expect.objectContaining({ label: 'Delete' }),
            }),
        );
    });

    it('executes delete when toast callback invoked', async () => {
        const { toast } = await import('sonner');
        mockFetch([mockCollections[1]]);
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('My Private Research')).toBeInTheDocument();
        });

        const deleteBtns = document.querySelectorAll('button[class*="hover:text-red"]');
        fireEvent.click(deleteBtns[0]);

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const actionCallback = (vi.mocked(toast).mock.calls[0][1] as any).action.onClick;
        await actionCallback();

        expect(globalThis.fetch).toHaveBeenCalledWith(
            expect.stringContaining('/api/collections/c2'),
            expect.objectContaining({ method: 'DELETE' }),
        );
    });

    it('shows toast error when toggle fetch fails', async () => {
        const { default: LibraryPage } = await importPage();
        const user = userEvent.setup();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText('Global Latin Texts')).toBeInTheDocument();
        });

        // Mock PATCH to fail
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false, status: 500,
            json: () => Promise.resolve({}),
        } as Response);

        const toggleBtns = screen.getAllByTitle(/able Collection/i);
        await user.click(toggleBtns[0]);

        const { toast } = await import('sonner');
        await waitFor(() => {
            expect(toast.error).toHaveBeenCalledWith('Failed to toggle collection status');
        });
    });

    it('shows non-401 error when fetch returns 500', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValue({
            ok: false, status: 500,
            json: () => Promise.resolve({}),
        } as Response);
        const { default: LibraryPage } = await importPage();
        await act(async () => { render(<LibraryPage />); });
        await waitFor(() => {
            expect(screen.getByText(/Failed to load collections/)).toBeInTheDocument();
        });
    });
});
