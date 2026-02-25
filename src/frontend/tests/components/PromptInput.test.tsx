import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { PromptInput } from '@/components/PromptInput';
import { toast } from 'sonner';

const savedPrompts = [
    { id: 1, title: 'Medieval Translation', content: 'Translate this medieval Latin text...' },
    { id: 2, title: 'Simple OCR', content: 'Transcribe the text from this manuscript.' },
];

describe('PromptInput', () => {
    const defaultProps = {
        prompt: '',
        setPrompt: vi.fn(),
        savedPrompts,
        isAuthenticated: true,
        loading: false,
        onPromptSaved: vi.fn(),
    };

    beforeEach(() => {
        vi.restoreAllMocks();
        defaultProps.setPrompt = vi.fn();
        defaultProps.onPromptSaved = vi.fn();
    });

    it('calls setPrompt when typing in textarea', async () => {
        const user = userEvent.setup();
        render(<PromptInput {...defaultProps} />);

        const textarea = screen.getByRole('textbox');
        await user.type(textarea, 'Translate');

        expect(defaultProps.setPrompt).toHaveBeenCalled();
    });

    it('fills textarea when a saved prompt is selected from dropdown', async () => {
        const user = userEvent.setup();
        render(<PromptInput {...defaultProps} />);

        // The prompt picker is a combobox
        const selects = screen.getAllByRole('combobox');
        // The first combobox is the prompt picker (has "Select from saved prompts" option)
        const promptPicker = selects[0];
        await user.selectOptions(promptPicker, '1');

        expect(defaultProps.setPrompt).toHaveBeenCalledWith('Translate this medieval Latin text...');
    });

    it('opens save modal and saves prompt via POST', async () => {
        vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
            ok: true,
            json: () => Promise.resolve({ id: 3 }),
        } as Response);

        const user = userEvent.setup();
        // Need prompt to be non-empty for "+ Save prompt" button to appear
        render(<PromptInput {...defaultProps} prompt="Some prompt content" />);

        // Click "+ Save prompt" to open the save modal
        const saveBtn = screen.getByText('+ Save prompt');
        await user.click(saveBtn);

        // Now the save modal should appear with a title input
        const titleInput = await screen.findByPlaceholderText('e.g., General Translation');
        await user.type(titleInput, 'My Prompt');

        // Click the "Save" button in the modal
        const confirmBtn = screen.getByText('Save');
        await user.click(confirmBtn);

        await waitFor(() => {
            expect(globalThis.fetch).toHaveBeenCalledWith(
                expect.stringContaining('/prompts'),
                expect.objectContaining({ method: 'POST' }),
            );
        });
    });

    it('hides save controls when unauthenticated', () => {
        render(<PromptInput {...defaultProps} isAuthenticated={false} prompt="some text" />);

        expect(screen.queryByText('+ Save prompt')).not.toBeInTheDocument();
    });
});
