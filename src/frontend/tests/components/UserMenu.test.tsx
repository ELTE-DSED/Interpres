import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import UserMenu from '@/components/UserMenu';
import * as hooks from '@/lib/hooks';

vi.mock('@/lib/hooks');

describe('UserMenu', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it('shows "Sign In" button when not authenticated', () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: null,
            authLoading: false,
            isAuthenticated: false,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        render(<UserMenu />);
        expect(screen.getByText('Sign In')).toBeInTheDocument();
    });

    it('calls handleSignIn when Sign In button clicked', async () => {
        const handleSignIn = vi.fn();
        vi.mocked(hooks.useUser).mockReturnValue({
            user: null,
            authLoading: false,
            isAuthenticated: false,
            handleSignIn,
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        const user = userEvent.setup();
        render(<UserMenu />);
        await user.click(screen.getByText('Sign In'));
        expect(handleSignIn).toHaveBeenCalled();
    });

    it('shows user profile image when user has picture', () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: 'https://example.com/avatar.jpg', api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        render(<UserMenu />);
        const img = screen.getByAltText('Test User');
        expect(img).toBeInTheDocument();
        expect(img).toHaveAttribute('src', 'https://example.com/avatar.jpg');
    });

    it('shows user initial when no picture', () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: undefined, api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        render(<UserMenu />);
        expect(screen.getByText('T')).toBeInTheDocument();
    });

    it('shows user name or email prefix', () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: undefined, picture: undefined, api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        render(<UserMenu />);
        expect(screen.getByText('test')).toBeInTheDocument();
    });

    it('opens dropdown with user info when clicked', async () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: 'https://example.com/avatar.jpg', api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        const user = userEvent.setup();
        render(<UserMenu />);

        await user.click(screen.getByText('Test User'));
        expect(screen.getByText('test@example.com')).toBeInTheDocument();
        expect(screen.getByText('Switch Account')).toBeInTheDocument();
        expect(screen.getByText('Sign Out')).toBeInTheDocument();
    });

    it('calls handleSignOut when Sign Out clicked', async () => {
        const handleSignOut = vi.fn();
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: 'https://example.com/avatar.jpg', api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut,
            refreshUser: vi.fn(),
        });
        const user = userEvent.setup();
        render(<UserMenu />);

        await user.click(screen.getByText('Test User'));
        await user.click(screen.getByText('Sign Out'));
        expect(handleSignOut).toHaveBeenCalled();
    });

    it('calls handleSignOut and handleSignIn when Switch Account clicked', async () => {
        const handleSignOut = vi.fn();
        const handleSignIn = vi.fn();
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: 'Test User', picture: 'https://example.com/avatar.jpg', api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn,
            handleSignOut,
            refreshUser: vi.fn(),
        });
        const user = userEvent.setup();
        render(<UserMenu />);

        await user.click(screen.getByText('Test User'));
        await user.click(screen.getByText('Switch Account'));
        expect(handleSignOut).toHaveBeenCalled();
        expect(handleSignIn).toHaveBeenCalled();
    });

    it('shows "Scholar" when user has no name', async () => {
        vi.mocked(hooks.useUser).mockReturnValue({
            user: { id: 'u1', email: 'test@example.com', name: undefined, picture: undefined, api_keys: {} },
            authLoading: false,
            isAuthenticated: true,
            handleSignIn: vi.fn(),
            handleSignOut: vi.fn(),
            refreshUser: vi.fn(),
        });
        const user = userEvent.setup();
        render(<UserMenu />);

        // Open dropdown
        await user.click(screen.getByText('test'));
        expect(screen.getByText('Scholar')).toBeInTheDocument();
    });
});
