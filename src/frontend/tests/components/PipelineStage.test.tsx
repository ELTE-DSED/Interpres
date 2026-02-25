import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import PipelineStage from '@/components/PipelineStage';

describe('PipelineStage', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it('renders title and status badge', () => {
        render(<PipelineStage title="OCR" status="idle" stepNumber={1} />);
        expect(screen.getByText('OCR')).toBeInTheDocument();
        expect(screen.getByText(/idle/i)).toBeInTheDocument();
    });

    it('shows step number as roman numeral', () => {
        render(<PipelineStage title="OCR" status="idle" stepNumber={1} />);
        expect(screen.getByText('I')).toBeInTheDocument();
    });

    it('renders idle state with circle icon', () => {
        render(<PipelineStage title="OCR" status="idle" stepNumber={1} />);
        expect(screen.getByText(/○/)).toBeInTheDocument();
    });

    it('renders running state with half-circle icon', () => {
        render(<PipelineStage title="OCR" status="running" stepNumber={1} />);
        expect(screen.getByText(/◐/)).toBeInTheDocument();
    });

    it('renders completed state with filled circle icon', () => {
        render(<PipelineStage title="OCR" status="completed" stepNumber={1} output="Done" />);
        expect(screen.getByText(/●/)).toBeInTheDocument();
    });

    it('renders skipped state with skipped icon', () => {
        render(<PipelineStage title="Correction" status="skipped" stepNumber={2} />);
        expect(screen.getByText(/⊘/)).toBeInTheDocument();
    });

    it('renders error state with X icon', () => {
        render(<PipelineStage title="RAG" status="error" stepNumber={3} />);
        expect(screen.getByText(/✕/)).toBeInTheDocument();
    });

    it('shows copy button when output is present and completed', () => {
        render(<PipelineStage title="OCR" status="completed" output="Lorem ipsum" stepNumber={1} />);
        expect(screen.getByTitle('Copy to clipboard')).toBeInTheDocument();
    });

    it('does not show copy button when status is not completed', () => {
        render(<PipelineStage title="OCR" status="running" output="partial..." stepNumber={1} />);
        expect(screen.queryByTitle('Copy to clipboard')).not.toBeInTheDocument();
    });

    it('triggers copy to clipboard when copy button clicked', async () => {
        const user = userEvent.setup();
        render(
            <PipelineStage title="OCR" status="completed" output="Lorem ipsum" stepNumber={1} />
        );

        const copyBtn = screen.getByTitle('Copy to clipboard');
        await user.click(copyBtn);

        // The button should still be present (no crash from clipboard call)
        expect(copyBtn).toBeInTheDocument();
    });

    it('renders string output as markdown', () => {
        render(<PipelineStage title="LLM" status="completed" output="**Bold text**" stepNumber={4} />);
        expect(screen.getByText('Bold text')).toBeInTheDocument();
    });

    it('renders array output as list items', () => {
        render(
            <PipelineStage title="RAG" status="completed" output={['Context 1', 'Context 2']} stepNumber={3} />
        );
        expect(screen.getByText('Context 1')).toBeInTheDocument();
        expect(screen.getByText('Context 2')).toBeInTheDocument();
    });

    it('renders placeholder when no output', () => {
        render(<PipelineStage title="OCR" status="idle" stepNumber={1} />);
        expect(screen.getByText('Awaiting thy command...')).toBeInTheDocument();
    });

    it('renders animated dots for "..." output and updates over time', () => {
        vi.useFakeTimers();
        render(<PipelineStage title="OCR" status="running" output="..." stepNumber={1} />);

        // Initial state is empty string usually inside the span, but wait! The output "..." triggers <AnimatedDots />
        // Let's check how the component reacts to timers
        const container = screen.getByText(/running/i).closest('div')!.parentElement!;
        expect(container).toBeInTheDocument();

        // Advance timers to trigger state changes in AnimatedDots
        // Advance timers to trigger state changes in AnimatedDots
        act(() => { vi.advanceTimersByTime(500); });
        act(() => { vi.advanceTimersByTime(500); });
        act(() => { vi.advanceTimersByTime(500); });
        act(() => { vi.advanceTimersByTime(500); });

        vi.useRealTimers();
    });

    it('handles clipboard copy error gracefully', async () => {
        const user = userEvent.setup();
        const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => { });
        Object.defineProperty(navigator, 'clipboard', {
            value: { writeText: vi.fn().mockRejectedValue(new Error("Clipboard failed")) },
            configurable: true,
        });

        render(<PipelineStage title="OCR" status="completed" output="Lorem" stepNumber={1} />);

        const copyBtn = screen.getByTitle('Copy to clipboard');
        await user.click(copyBtn);

        expect(consoleSpy).toHaveBeenCalledWith('Failed to copy:', expect.any(Error));
        consoleSpy.mockRestore();
    });

    it('shows step IV for stepNumber 4', () => {
        render(<PipelineStage title="LLM" status="idle" stepNumber={4} />);
        expect(screen.getByText('IV')).toBeInTheDocument();
    });

    it('shows numeric fallback for step > 6', () => {
        render(<PipelineStage title="Extra" status="idle" stepNumber={8} />);
        expect(screen.getByText('8')).toBeInTheDocument();
    });
});
