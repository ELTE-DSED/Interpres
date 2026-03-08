import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');
vi.mock('sonner', () => ({ toast: Object.assign(vi.fn(), { success: vi.fn(), error: vi.fn() }) }));
vi.mock('next/navigation', () => ({ usePathname: vi.fn(() => '/settings/api-keys') }));
vi.mock('next/link', () => ({ default: ({ children, ...props }: { children: React.ReactNode; href: string }) => <a {...props}>{children}</a> }));
vi.mock('next/image', () => ({ default: (props: any) => <img alt={props.alt || ""} {...props} /> }));

const importPage = () => import('@/app/settings/api-keys/page');

function mockFetch(data: unknown, status = 200) {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        json: () => Promise.resolve(data),
    } as Response);
}

const mockKeys = [
    {
        id: 1,
        provider: 'gemini',
        name: 'Production Key',
        masked_key: 'AIza...XXXX',
        is_active: true,
        created_at: '2024-01-01T00:00:00Z',
    },
    {
        id: 2,
        provider: 'openai',
        name: 'OpenAI Key',
        masked_key: 'sk-...XXXX',
        is_active: false,
        created_at: '2024-02-01T00:00:00Z',
    },
];

describe('ApiKeysPage', () => {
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
        mockFetch(mockKeys);
    });

    it('renders page title', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('API KEYS')).toBeInTheDocument();
        });
    });

    it('loads and displays API keys grouped by provider', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
            expect(screen.getByText('OpenAI Key')).toBeInTheDocument();
        });
    });

    it('shows masked key values', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('AIza...XXXX')).toBeInTheDocument();
            expect(screen.getByText('sk-...XXXX')).toBeInTheDocument();
        });
    });

    it('shows active badge for active key', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Active')).toBeInTheDocument();
        });
    });

    it('shows 401 error with login prompt', async () => {
        mockFetch({}, 401);
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText(/Please sign in to manage API keys/)).toBeInTheDocument();
            expect(screen.getAllByText('Sign In').length).toBeGreaterThan(0);
        });
    });

    it('shows generic error on fetch failure', async () => {
        vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('Network error'));
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText(/Network error/)).toBeInTheDocument();
        });
    });

    it('opens add key form and submits', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));
        const keyInput = await screen.findByPlaceholderText('Enter your API key');
        await user.type(keyInput, 'test-key-123');
        await user.click(screen.getByText('Save Key'));

        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/user/api-keys/'),
                expect.objectContaining({ method: 'POST' }),
            );
        });
    });

    it('closes add key form on Cancel', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));
        expect(screen.getByText('Save Key')).toBeInTheDocument();

        await user.click(screen.getByText('Cancel'));
        await waitFor(() => {
            expect(screen.queryByPlaceholderText('Enter your API key')).not.toBeInTheDocument();
        });
    });

    it('shows empty state when no keys', async () => {
        mockFetch([]);
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getAllByText('No keys configured').length).toBeGreaterThan(0);
        });
    });

    it('shows provider sections (Google Gemini, OpenAI)', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Google Gemini')).toBeInTheDocument();
            expect(screen.getByText('OpenAI')).toBeInTheDocument();
        });
    });

    it('disables Save Key button when key input is empty', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));
        // Save Key button should be disabled when empty
        const saveBtn = screen.getByText('Save Key').closest('button')!;
        expect(saveBtn).toBeDisabled();

        // After typing, it should be enabled
        const keyInput = screen.getByPlaceholderText('Enter your API key');
        await user.type(keyInput, 'test-key');
        expect(saveBtn).not.toBeDisabled();
    });

    it('shows provider dropdown when Add Key form is open', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));
        // Should show provider dropdown with display name
        const providerSelect = screen.getByDisplayValue('Google Gemini');
        expect(providerSelect).toBeInTheDocument();
    });

    it('handles adding key with custom name', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));
        const nameInput = screen.getByPlaceholderText('e.g., Personal, Work, Project X');
        await user.type(nameInput, 'My Custom Key');
        const keyInput = screen.getByPlaceholderText('Enter your API key');
        await user.type(keyInput, 'my-api-key-value');
        await user.click(screen.getByText('Save Key'));

        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/user/api-keys/'),
                expect.objectContaining({
                    method: 'POST',
                    body: expect.stringContaining('My Custom Key'),
                }),
            );
        });
    });

    it('shows Activate button for inactive keys', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            // OpenAI key is inactive, should have Activate button
            expect(screen.getByText('Activate')).toBeInTheDocument();
        });
    });

    it('calls handleActivateKey when Activate clicked', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Activate')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Activate'));
        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/user/api-keys/activate'),
                expect.objectContaining({ method: 'POST' }),
            );
        });
    });

    it('calls toast for delete key confirmation', async () => {
        const { toast } = await import('sonner');
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        // Find any delete button (red text)
        const deleteBtns = document.querySelectorAll('button[class*="text-red"]');
        expect(deleteBtns.length).toBeGreaterThan(0);
        fireEvent.click(deleteBtns[0]);

        expect(toast).toHaveBeenCalledWith(
            'Delete API Key?',
            expect.objectContaining({
                action: expect.objectContaining({ label: 'Delete' }),
            }),
        );
    });

    it('executes delete key when toast callback invoked', async () => {
        const { toast } = await import('sonner');
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        const deleteBtns = document.querySelectorAll('button[class*="text-red"]');
        fireEvent.click(deleteBtns[0]);

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const actionCallback = (vi.mocked(toast).mock.calls[0][1] as any).action.onClick;
        await actionCallback();

        expect(globalThis.fetch).toHaveBeenCalledWith(
            expect.stringContaining('/user/api-keys/id/'),
            expect.objectContaining({ method: 'DELETE' }),
        );
    });

    it('shows error when add key fails', async () => {
        // First call returns keys, second call (POST) fails
        vi.spyOn(globalThis, 'fetch')
            .mockResolvedValueOnce({ ok: true, status: 200, json: () => Promise.resolve(mockKeys) } as Response)
            .mockResolvedValueOnce({ ok: false, status: 500, json: () => Promise.resolve({}) } as Response);

        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));
        const keyInput = screen.getByPlaceholderText('Enter your API key');
        await user.type(keyInput, 'test-key');
        await user.click(screen.getByText('Save Key'));

        await waitFor(() => {
            expect(screen.getByText(/Failed to save/)).toBeInTheDocument();
        });
    });

    it('handles activate key failure with non-Error object', async () => {
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        // Mock activate to throw a non-Error string
        vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce('activate network down');

        // Find and click the "Activate" button for the inactive key
        const activateBtns = screen.getAllByText('Activate');
        fireEvent.click(activateBtns[0]);

        await waitFor(() => {
            expect(screen.getByText('Failed to activate')).toBeInTheDocument();
        });
    });

    it('handles delete key failure with non-Error object', async () => {
        const { toast } = await import('sonner');
        const { default: Page } = await importPage();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        const deleteBtns = document.querySelectorAll('button[class*="text-red"]');
        fireEvent.click(deleteBtns[0]);

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const actionCallback = (vi.mocked(toast).mock.calls[0][1] as any).action.onClick;

        // Mock delete to throw a non-Error string to hit the String(err) fallback
        vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce('network down');

        await actionCallback();
        expect(toast.error).toHaveBeenCalledWith('Failed to delete');
    });

    it('renders the add key modal with form fields', async () => {
        const { default: Page } = await importPage();
        const user = userEvent.setup();
        render(<Page />);
        await waitFor(() => {
            expect(screen.getByText('Production Key')).toBeInTheDocument();
        });

        await user.click(screen.getByText('Add Key'));

        expect(screen.getByText('Add New API Key')).toBeInTheDocument();
        expect(screen.getByText('Provider')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Enter your API key')).toBeInTheDocument();
    });
});
