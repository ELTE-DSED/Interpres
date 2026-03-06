// Shared types for the Interpres application

export interface PipelineResult {
    ocr_text: string;
    corrected_text: string;
    rag_context: string[];
    translation: string;
    note: string;
    llm_response_raw?: string;
    final_prompt?: string;
    translation_id?: number;
}

export interface SubModel {
    id: string;
    name: string;
}

export interface ModelOption {
    id: string;
    name: string;
    description: string;
    accepts_model_input?: boolean;
    default_model?: string;
    sub_models?: SubModel[];
}

export interface AvailableModels {
    ocr: ModelOption[];
    correction: ModelOption[];
    llm: ModelOption[];
    rag: ModelOption[];
}

export interface User {
    id: string;
    email: string;
    name?: string;
    picture?: string;
    api_keys: Record<string, boolean>;
}

export interface SavedPrompt {
    id: number;
    title: string;
    content: string;
}

export interface PipelineStatus {
    ocr: 'idle' | 'running' | 'completed' | 'skipped' | 'error' | 'cancelled';
    correction: 'idle' | 'running' | 'completed' | 'skipped' | 'error' | 'cancelled';
    rag: 'idle' | 'running' | 'completed' | 'skipped' | 'error' | 'cancelled';
    llm: 'idle' | 'running' | 'completed' | 'skipped' | 'error' | 'cancelled';
}

export interface PartialResults {
    ocr_text?: string;
    corrected_text?: string;
    rag_context?: string[];
    llm_response?: string;  // raw streamed JSON chunks during streaming
    translation?: string;   // parsed translation after completion
    note?: string;           // parsed note after completion
}

export interface JobResult {
    filename: string;
    translation_id?: string | number;
    status: string;
    error?: string;
}

export interface JobProgress {
    current: number;
    total: number;
    current_file?: string;
    processing_files?: string[];
}

export interface Job {
    id: string;
    status: 'queued' | 'processing' | 'completed' | 'failed' | 'cancelling' | 'cancelled';
    created_at: string;
    updated_at: string;
    result_json?: {
        items?: JobResult[];
        progress?: JobProgress;
        error?: string;
        pipeline_result?: PipelineResult;
        pipeline_status?: PipelineStatus;
        partial_results?: PartialResults;
    };
}

export interface Collection {
    id: string;
    name: string;
    description: string | null;
    scope: string;
    embedding_model: string;
    collection_key: string;
    is_enabled: boolean;
    document_count: number;
    created_at: string | null;
}

export interface Translation {
    id: number;
    image_name: string | null;
    image_path: string | null;
    ocr_model: string | null;
    correction_model: string | null;
    rag_model: string | null;
    llm_model: string | null;
    ocr_text: string | null;
    corrected_text: string | null;
    rag_context: string[];
    llm_response: string | null;
    prompt: string | null;
    final_prompt: string | null;
    note: string | null;
    created_at: string;
    is_shared?: boolean;
    share_id?: string | null;
}

export const API_URL = process.env.NEXT_PUBLIC_API_URL;
