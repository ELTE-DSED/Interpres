// Shared types for the Interpres application

export interface PipelineResult {
    ocr_text: string;
    corrected_text: string;
    rag_context: string[];
    llm_response: string;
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
    ocr: 'idle' | 'running' | 'completed' | 'skipped';
    correction: 'idle' | 'running' | 'completed' | 'skipped';
    rag: 'idle' | 'running' | 'completed' | 'skipped';
    llm: 'idle' | 'running' | 'completed' | 'skipped';
}

export interface PartialResults {
    ocr_text?: string;
    corrected_text?: string;
    rag_context?: string[];
    llm_response?: string;
}

export interface JobResult {
    filename: string;
    translation_id: number;
    status: string;
    error?: string;
}

export interface Job {
    job_id: string;
    status: 'queued' | 'processing' | 'completed' | 'failed';
    created_at: string;
    updated_at: string;
    result?: {
        items?: JobResult[];
        error?: string;
    };
}

export const API_URL = "http://localhost:8001";
