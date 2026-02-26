"use client";

import { SelectDropdown, ModelVariantInput, SubModelSelect } from "@/components/FormControls";
import { AvailableModels, ModelOption, Collection } from "@/lib/types";

interface ModelConfigPanelProps {
    availableModels: AvailableModels | null;
    loading: boolean;
    // Model selections
    ocrModel: string;
    setOcrModel: (v: string) => void;
    correctionModel: string;
    setCorrectionModel: (v: string) => void;
    ragModel: string;
    setRagModel: (v: string) => void;
    llmModel: string;
    setLlmModel: (v: string) => void;
    // Model variants
    ocrModelVariant: string;
    setOcrModelVariant: (v: string) => void;
    correctionModelVariant: string;
    setCorrectionModelVariant: (v: string) => void;
    llmModelVariant: string;
    setLlmModelVariant: (v: string) => void;
    // Computed selections
    selectedOcrModel: ModelOption | undefined;
    selectedCorrectionModel: ModelOption | undefined;
    selectedLlmModel: ModelOption | undefined;
    // Collections
    collections: Collection[];
    selectedCollections: string[];
    setSelectedCollections: React.Dispatch<React.SetStateAction<string[]>>;
}

export default function ModelConfigPanel({
    availableModels,
    loading,
    ocrModel, setOcrModel,
    correctionModel, setCorrectionModel,
    ragModel, setRagModel,
    llmModel, setLlmModel,
    ocrModelVariant, setOcrModelVariant,
    correctionModelVariant, setCorrectionModelVariant,
    llmModelVariant, setLlmModelVariant,
    selectedOcrModel,
    selectedCorrectionModel,
    selectedLlmModel,
    collections,
    selectedCollections, setSelectedCollections,
}: ModelConfigPanelProps) {
    return (
        <div
            className="rounded-lg p-5"
            style={{
                background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                border: '1px solid rgba(201, 162, 39, 0.3)',
                boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
            }}
        >
            <h2 className="text-lg font-semibold mb-4 flex items-center gap-2" style={{ fontFamily: 'Cinzel, serif', color: '#f5f0e6' }}>
                <span style={{ color: '#c9a227' }}>⚙</span> Model Configuration
            </h2>

            {availableModels ? (
                <>
                    <SelectDropdown label="OCR Model" value={ocrModel} onChange={setOcrModel} options={availableModels.ocr} icon="📜" disabled={loading} />

                    {selectedOcrModel?.accepts_model_input && (
                        <ModelVariantInput
                            label="Model Name"
                            value={ocrModelVariant}
                            onChange={setOcrModelVariant}
                            placeholder="Enter model name"
                            defaultValue={selectedOcrModel?.default_model}
                            disabled={loading}
                        />
                    )}

                    {selectedOcrModel?.sub_models && selectedOcrModel.sub_models.length > 0 && (
                        <SubModelSelect
                            label="Script Variant"
                            value={ocrModelVariant}
                            onChange={setOcrModelVariant}
                            options={selectedOcrModel.sub_models}
                            disabled={loading}
                        />
                    )}

                    <SelectDropdown label="Correction Model" value={correctionModel} onChange={setCorrectionModel} options={availableModels.correction} icon="✒" disabled={loading} />

                    {(selectedCorrectionModel?.sub_models?.length ?? 0) > 0 && (
                        <SubModelSelect
                            label="Correction Variant"
                            value={correctionModelVariant}
                            onChange={setCorrectionModelVariant}
                            options={selectedCorrectionModel!.sub_models!}
                            disabled={loading}
                        />
                    )}

                    <SelectDropdown label="RAG Retrieval" value={ragModel} onChange={setRagModel} options={availableModels.rag} icon="📚" disabled={loading} />

                    {ragModel === "lancedb" && collections.length > 0 && (
                        <div className="mb-4 ml-4 pl-4" style={{ borderLeft: '2px solid rgba(201, 162, 39, 0.3)' }}>
                            <span className="block mb-2 text-xs font-medium" style={{ color: '#8b7355', fontFamily: 'Cinzel, serif' }}>
                                Select Knowledge Bases
                            </span>
                            <div className="space-y-2">
                                {collections.map(c => (
                                    <label key={c.id} htmlFor={`col-${c.id}`} className={`flex items-start gap-2 text-sm ${loading ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer hover:text-[var(--gold)]'} transition-colors`} style={{ color: selectedCollections.includes(c.id) ? '#f5f0e6' : '#a39b8b' }}>
                                        <input
                                            id={`col-${c.id}`}
                                            type="checkbox"
                                            className="mt-1"
                                            style={{ accentColor: '#c9a227' }}
                                            checked={selectedCollections.includes(c.id)}
                                            onChange={(e) => {
                                                if (e.target.checked) {
                                                    setSelectedCollections(prev => [...prev, c.id]);
                                                } else {
                                                    setSelectedCollections(prev => prev.filter(k => k !== c.id));
                                                }
                                            }}
                                            disabled={loading}
                                        />
                                        <div>
                                            <div className="font-medium" style={{ fontFamily: 'Cormorant Garamond, serif' }}>{c.name}</div>
                                            <div className="text-xs" style={{ color: '#8b7355' }}>{c.description}</div>
                                        </div>
                                    </label>
                                ))}
                            </div>
                        </div>
                    )}

                    <SelectDropdown label="LLM Model" value={llmModel} onChange={setLlmModel} options={availableModels.llm} icon="🔮" disabled={loading} />

                    {selectedLlmModel?.accepts_model_input && (
                        <ModelVariantInput
                            label="Model Name"
                            value={llmModelVariant}
                            onChange={setLlmModelVariant}
                            placeholder="Enter model name"
                            defaultValue={selectedLlmModel?.default_model}
                            disabled={loading}
                        />
                    )}

                    {selectedLlmModel?.sub_models && selectedLlmModel.sub_models.length > 0 && (
                        <SubModelSelect
                            label="Model Variant"
                            value={llmModelVariant}
                            onChange={setLlmModelVariant}
                            options={selectedLlmModel.sub_models}
                            disabled={loading}
                        />
                    )}
                </>
            ) : (
                <p className="text-sm italic" style={{ color: '#8b7355' }}>Loading models...</p>
            )}
        </div>
    );
}
