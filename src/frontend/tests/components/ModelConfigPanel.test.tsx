import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ModelConfigPanel from '@/components/ModelConfigPanel';
import type { AvailableModels, ModelOption, Collection } from '@/lib/types';

const mockModels: AvailableModels = {
    ocr: [
        { id: 'paddleocr', name: 'PaddleOCR', accepts_model_input: true, default_model: 'trocr-base-handwritten' } as ModelOption,
        { id: 'tesseract', name: 'Tesseract', sub_models: [{ id: 'eng', name: 'English' }, { id: 'lat', name: 'Latin' }] } as ModelOption,
    ],
    correction: [
        { id: 'skip', name: 'Skip' } as ModelOption,
        { id: 'gemini', name: 'Gemini', sub_models: [{ id: 'flash', name: 'Flash' }] } as ModelOption,
    ],
    rag: [
        { id: 'lancedb', name: 'LanceDB' } as ModelOption,
        { id: 'skip', name: 'Skip' } as ModelOption,
    ],
    llm: [
        { id: 'gemini', name: 'Gemini', accepts_model_input: true, default_model: 'gemini-2.0-flash' } as ModelOption,
        { id: 'openai', name: 'OpenAI', sub_models: [{ id: 'gpt4', name: 'GPT-4' }] } as ModelOption,
    ],
};

const mockCollections: Collection[] = [
    { id: 'c1', name: 'Medieval Texts', description: 'Latin manuscripts', scope: 'private', is_enabled: true, document_count: 5, created_at: '2024-01-01', collection_key: 'medieval', embedding_model: 'bge-m3' },
    { id: 'c2', name: 'Greek Papyri', description: 'Ancient Greek docs', scope: 'global', is_enabled: true, document_count: 10, created_at: '2024-01-02', collection_key: 'greek', embedding_model: 'bge-m3' },
];

const defaultProps = {
    availableModels: mockModels,
    loading: false,
    ocrModel: 'paddleocr', setOcrModel: vi.fn(),
    correctionModel: 'skip', setCorrectionModel: vi.fn(),
    ragModel: 'lancedb', setRagModel: vi.fn(),
    llmModel: 'gemini', setLlmModel: vi.fn(),
    ocrModelVariant: '', setOcrModelVariant: vi.fn(),
    correctionModelVariant: '', setCorrectionModelVariant: vi.fn(),
    llmModelVariant: '', setLlmModelVariant: vi.fn(),
    selectedOcrModel: mockModels.ocr[0],
    selectedCorrectionModel: mockModels.correction[0],
    selectedLlmModel: mockModels.llm[0],
    collections: mockCollections,
    selectedCollections: ['c1'],
    setSelectedCollections: vi.fn(),
};

describe('ModelConfigPanel', () => {
    it('renders Model Configuration heading', () => {
        render(<ModelConfigPanel {...defaultProps} />);
        expect(screen.getByText('Model Configuration')).toBeInTheDocument();
    });

    it('renders all 4 model dropdowns', () => {
        render(<ModelConfigPanel {...defaultProps} />);
        expect(screen.getByText('OCR Model')).toBeInTheDocument();
        expect(screen.getByText('Correction Model')).toBeInTheDocument();
        expect(screen.getByText('RAG Retrieval')).toBeInTheDocument();
        expect(screen.getByText('LLM Model')).toBeInTheDocument();
    });

    it('shows model variant input when OCR model accepts_model_input', () => {
        render(<ModelConfigPanel {...defaultProps} selectedOcrModel={mockModels.ocr[0]} />);
        const modelNameLabels = screen.getAllByText(/Model Name/);
        expect(modelNameLabels.length).toBeGreaterThanOrEqual(1);
        expect(screen.getByText(/trocr-base-handwritten/)).toBeInTheDocument();
    });

    it('shows ocr sub_models dropdown when OCR model has sub_models', () => {
        render(<ModelConfigPanel {...defaultProps} selectedOcrModel={mockModels.ocr[1]} />);
        expect(screen.getByText('Script Variant')).toBeInTheDocument();
    });

    it('shows correction sub_models dropdown when correction model has sub_models', () => {
        render(<ModelConfigPanel {...defaultProps} selectedCorrectionModel={mockModels.correction[1]} />);
        expect(screen.getByText('Correction Variant')).toBeInTheDocument();
    });

    it('shows LLM model variant input when LLM model accepts_model_input', () => {
        render(<ModelConfigPanel {...defaultProps} selectedLlmModel={mockModels.llm[0]} />);
        const modelNameLabels = screen.getAllByText(/Model Name/);
        expect(modelNameLabels.length).toBeGreaterThanOrEqual(1);
    });

    it('shows LLM sub_models dropdown when LLM model has sub_models', () => {
        render(<ModelConfigPanel {...defaultProps} selectedLlmModel={mockModels.llm[1]} />);
        expect(screen.getByText('Model Variant')).toBeInTheDocument();
    });

    it('shows "Loading models..." when availableModels is null', () => {
        render(<ModelConfigPanel {...defaultProps} availableModels={null} />);
        expect(screen.getByText('Loading models...')).toBeInTheDocument();
    });

    it('renders collection checkboxes when ragModel is lancedb', () => {
        render(<ModelConfigPanel {...defaultProps} ragModel="lancedb" />);
        expect(screen.getByText('Select Knowledge Bases')).toBeInTheDocument();
        expect(screen.getByText('Medieval Texts')).toBeInTheDocument();
        expect(screen.getByText('Greek Papyri')).toBeInTheDocument();
    });

    it('does not show collections when ragModel is not lancedb', () => {
        render(<ModelConfigPanel {...defaultProps} ragModel="skip" />);
        expect(screen.queryByText('Select Knowledge Bases')).not.toBeInTheDocument();
    });

    it('calls setSelectedCollections when checking a collection', () => {
        const setSelectedCollections = vi.fn();
        render(<ModelConfigPanel {...defaultProps} selectedCollections={['c1']} setSelectedCollections={setSelectedCollections} />);

        // Find the unchecked checkbox for "Greek Papyri" (c2 not in selectedCollections)
        const checkboxes = screen.getAllByRole('checkbox');
        const uncheckedCheckbox = checkboxes.find(cb => !(cb as HTMLInputElement).checked);
        expect(uncheckedCheckbox).toBeDefined();
        fireEvent.click(uncheckedCheckbox!);
        expect(setSelectedCollections).toHaveBeenCalled();
    });

    it('calls setSelectedCollections when unchecking a collection', () => {
        const setSelectedCollections = vi.fn();
        render(<ModelConfigPanel {...defaultProps} selectedCollections={['c1', 'c2']} setSelectedCollections={setSelectedCollections} />);

        // Find a checked checkbox and uncheck it
        const checkboxes = screen.getAllByRole('checkbox');
        const checkedCheckbox = checkboxes.find(cb => (cb as HTMLInputElement).checked);
        expect(checkedCheckbox).toBeDefined();
        fireEvent.click(checkedCheckbox!);
        expect(setSelectedCollections).toHaveBeenCalled();
    });
});
