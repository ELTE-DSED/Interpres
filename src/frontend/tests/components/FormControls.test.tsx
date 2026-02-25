import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SelectDropdown, ModelVariantInput, SubModelSelect } from '@/components/FormControls';

describe('SelectDropdown', () => {
    const options = [
        { id: 'trocr', name: 'TrOCR' },
        { id: 'paddle', name: 'PaddleOCR' },
    ];

    it('renders all options and calls onChange on selection', async () => {
        const onChange = vi.fn();
        const user = userEvent.setup();

        render(
            <SelectDropdown
                label="OCR Model"
                value="trocr"
                onChange={onChange}
                options={options}
                icon="📜"
            />
        );

        expect(screen.getByText('📜')).toBeInTheDocument();
        expect(screen.getByText('OCR Model')).toBeInTheDocument();

        const select = screen.getByRole('combobox');
        expect(select).toHaveValue('trocr');

        await user.selectOptions(select, 'paddle');
        expect(onChange).toHaveBeenCalledWith('paddle');
    });

    it('is disabled when disabled=true', () => {
        render(
            <SelectDropdown
                label="OCR Model"
                value="trocr"
                onChange={vi.fn()}
                options={options}
                icon="📜"
                disabled
            />
        );

        expect(screen.getByRole('combobox')).toBeDisabled();
    });
});

describe('ModelVariantInput', () => {
    it('displays default value hint', () => {
        render(
            <ModelVariantInput
                label="Model Name"
                value=""
                onChange={vi.fn()}
                placeholder="Enter model name"
                defaultValue="gemini-2.0-flash"
            />
        );

        expect(screen.getByText(/default: gemini-2.0-flash/)).toBeInTheDocument();
    });

    it('calls onChange as user types', async () => {
        const onChange = vi.fn();
        const user = userEvent.setup();

        render(
            <ModelVariantInput
                label="Model Name"
                value=""
                onChange={onChange}
                placeholder="Enter model name"
            />
        );

        const input = screen.getByPlaceholderText('Enter model name');
        await user.type(input, 'gpt-4o');

        expect(onChange).toHaveBeenCalled();
        expect(onChange.mock.calls.length).toBeGreaterThanOrEqual(5); // g, p, t, -, 4...
    });

    it('is disabled when disabled=true', () => {
        render(
            <ModelVariantInput
                label="Model Name"
                value=""
                onChange={vi.fn()}
                placeholder="Enter model name"
                disabled
            />
        );

        expect(screen.getByPlaceholderText('Enter model name')).toBeDisabled();
    });
});

describe('SubModelSelect', () => {
    const options = [
        { id: 'latin', name: 'Latin Script' },
        { id: 'gothic', name: 'Gothic Script' },
    ];

    it('renders sub-model options and selects', async () => {
        const onChange = vi.fn();
        const user = userEvent.setup();

        render(
            <SubModelSelect
                label="Script Variant"
                value="latin"
                onChange={onChange}
                options={options}
            />
        );

        expect(screen.getByText('Script Variant')).toBeInTheDocument();

        const select = screen.getByRole('combobox');
        await user.selectOptions(select, 'gothic');
        expect(onChange).toHaveBeenCalledWith('gothic');
    });
});
