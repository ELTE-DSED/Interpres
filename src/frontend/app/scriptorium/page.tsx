"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import Link from "next/link";
import { toast } from "sonner";
import PipelineStage from "@/components/PipelineStage";
import UserMenu from "@/components/UserMenu";
import ApiKeyModal from "@/components/ApiKeyModal";
import BatchProgressPanel from "@/components/BatchProgressPanel";
import { SelectDropdown, ModelVariantInput, SubModelSelect } from "@/components/FormControls";
import { ImageUpload } from "@/components/ImageUpload";
import { PromptInput } from "@/components/PromptInput";
import ReactMarkdown from "react-markdown";
import { useJobPolling } from "@/lib/hooks"; // Import custom hook
import {
  PipelineResult,
  AvailableModels,
  User,
  SavedPrompt,
  PipelineStatus,
  PartialResults,
  API_URL
} from "@/lib/types";


export default function Home() {
  const [prompt, setPrompt] = useState("");
  // Unified state: always use files array
  const [files, setFiles] = useState<File[]>([]);
  const [currentJobId, setCurrentJobId] = useState<string | null>(null);

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PipelineResult | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [imageUrl, setImageUrl] = useState("");
  const [urlLoading, setUrlLoading] = useState(false);

  // Pipeline stage status tracking
  const [pipelineStatus, setPipelineStatus] = useState<PipelineStatus>({
    ocr: 'idle',
    correction: 'idle',
    rag: 'idle',
    llm: 'idle',
  });

  // Partial results that update as each stage completes
  const [partialResults, setPartialResults] = useState<PartialResults>({});

  const [availableModels, setAvailableModels] = useState<AvailableModels | null>(null);
  const [ocrModel, setOcrModel] = useState("paddleocr");
  const [correctionModel, setCorrectionModel] = useState("skip");
  const [ragModel, setRagModel] = useState("lancedb");
  const [llmModel, setLlmModel] = useState("gemini");

  // Model variant inputs for API models and sub-models
  const [ocrModelVariant, setOcrModelVariant] = useState("");
  const [correctionModelVariant, setCorrectionModelVariant] = useState("");
  const [llmModelVariant, setLlmModelVariant] = useState("");

  // Auth state
  const [user, setUser] = useState<User | null>(null);
  const [showSettings, setShowSettings] = useState(false);

  // Saved prompts for picker
  const [savedPrompts, setSavedPrompts] = useState<SavedPrompt[]>([]);

  // Final prompt display (with RAG context)
  const [finalPrompt, setFinalPrompt] = useState<string>("");

  // Abort controller for stopping requests
  const abortControllerRef = useRef<AbortController | null>(null);

  // Poll for job status if we have a job ID
  const { job: batchJob, setJobId: setPollingJobId } = useJobPolling(currentJobId);

  // Derived mode state
  const isBatchMode = currentJobId !== null || (files.length > 1);
  const isAuthenticated = !!user;

  // Clean URL params on mount (e.g. after OAuth redirect)
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.has("error")) {
      // Handle OAuth error
      console.error("OAuth error:", urlParams.get("error"));
    }
    // Clean URL
    if (window.location.search) {
      window.history.replaceState({}, "", "/scriptorium");
    }
  }, []);

  // Fetch user info via cookie-based auth
  const fetchUser = useCallback(() => {
    fetch(`${API_URL}/auth/me`, {
      credentials: "include",
    })
      .then(res => res.ok ? res.json() : Promise.reject())
      .then(data => setUser(data))
      .catch(() => {
        setUser(null);
      });
  }, []);

  useEffect(() => { fetchUser(); }, [fetchUser]);

  // Fetch available models
  useEffect(() => {
    fetch(`${API_URL}/models`)
      .then(res => res.json())
      .then(data => setAvailableModels(data))
      .catch(err => console.error("Failed to fetch models:", err));
  }, []);

  // Check for selected prompt from prompts gallery
  useEffect(() => {
    const selectedPrompt = sessionStorage.getItem('selected_prompt');
    if (selectedPrompt) {
      setPrompt(selectedPrompt);
      sessionStorage.removeItem('selected_prompt');
    }
  }, []);

  // Fetch saved prompts when logged in
  const fetchSavedPrompts = useCallback(() => {
    if (user) {
      fetch(`${API_URL}/prompts`, {
        credentials: "include",
      })
        .then(res => res.json())
        .then(data => setSavedPrompts(data.prompts || []))
        .catch(() => setSavedPrompts([]));
    } else {
      setSavedPrompts([]);
    }
  }, [user]);

  useEffect(() => {
    fetchSavedPrompts();
  }, [fetchSavedPrompts]);

  // Restore pending settings after login
  useEffect(() => {
    if (user) {
      const pendingSettings = sessionStorage.getItem('pending_settings');
      if (pendingSettings) {
        try {
          const settings = JSON.parse(pendingSettings);
          if (settings.prompt) setPrompt(settings.prompt);
          if (settings.ocrModel) setOcrModel(settings.ocrModel);
          if (settings.correctionModel) setCorrectionModel(settings.correctionModel);
          if (settings.ragModel) setRagModel(settings.ragModel);
          if (settings.llmModel) setLlmModel(settings.llmModel);
          if (settings.ocrModelVariant) setOcrModelVariant(settings.ocrModelVariant);
          if (settings.correctionModelVariant) setCorrectionModelVariant(settings.correctionModelVariant);
          if (settings.llmModelVariant) setLlmModelVariant(settings.llmModelVariant);

          if (settings.hasFiles) {
            toast.success("Settings restored! Please re-upload your image to continue.");
          } else {
            toast.success("Greetings, Scribe. Your quill awaits.");
          }
        } catch (e) {
          console.error("Failed to restore settings", e);
        } finally {
          sessionStorage.removeItem('pending_settings');
        }
      }
    }
  }, [user]);

  const handleLogin = () => {
    // Save current state before redirecting
    const settings = {
      prompt,
      ocrModel,
      correctionModel,
      ragModel,
      llmModel,
      ocrModelVariant,
      correctionModelVariant,
      llmModelVariant,
      hasFiles: files.length > 0
    };
    sessionStorage.setItem('pending_settings', JSON.stringify(settings));
    window.location.href = `${API_URL}/auth/login`;
  };

  const handleLogout = () => {
    // Clear the HttpOnly cookie via the backend
    window.location.href = `${API_URL}/auth/logout`;
  };

  // Check if selected model accepts model input or has sub-models
  const getSelectedOcrModel = () => availableModels?.ocr.find(m => m.id === ocrModel);
  const getSelectedCorrectionModel = () => availableModels?.correction.find(m => m.id === correctionModel);
  const getSelectedLlmModel = () => availableModels?.llm.find(m => m.id === llmModel);

  // Reset variant when model changes
  useEffect(() => {
    const selectedOcr = getSelectedOcrModel();
    if (selectedOcr?.default_model) {
      setOcrModelVariant(selectedOcr.default_model);
    } else if (selectedOcr?.sub_models?.length) {
      setOcrModelVariant(selectedOcr.sub_models[0].id);
    } else {
      setOcrModelVariant("");
    }
  }, [ocrModel, availableModels]);

  useEffect(() => {
    const selectedCorrection = getSelectedCorrectionModel();
    if (selectedCorrection?.default_model) {
      setCorrectionModelVariant(selectedCorrection.default_model);
    } else if (selectedCorrection?.sub_models?.length) {
      setCorrectionModelVariant(selectedCorrection.sub_models[0].id);
    } else {
      setCorrectionModelVariant("");
    }
  }, [correctionModel, availableModels]);

  useEffect(() => {
    const selectedLlm = getSelectedLlmModel();
    if (selectedLlm?.default_model) {
      setLlmModelVariant(selectedLlm.default_model);
    } else {
      setLlmModelVariant("");
    }
  }, [llmModel, availableModels]);


  const startBatchJob = async () => {
    if (!files || files.length === 0) {
      toast.error("Please select files to upload.");
      return;
    }
    if (!isAuthenticated) {
      toast.error("You must be logged in to use batch mode.");
      handleLogin();
      return;
    }

    setLoading(true);

    const formData = new FormData();
    files.forEach(f => formData.append("files", f));
    formData.append("prompt", prompt);
    formData.append("ocr_model", ocrModel);
    formData.append("correction_model", correctionModel);
    formData.append("rag_model", ragModel);
    formData.append("llm_model", llmModel);

    if (ocrModelVariant.trim()) formData.append("ocr_model_variant", ocrModelVariant.trim());
    if (correctionModelVariant.trim()) formData.append("correction_model_variant", correctionModelVariant.trim());
    if (llmModelVariant.trim()) formData.append("llm_model_variant", llmModelVariant.trim());

    try {
      const res = await fetch(`${API_URL}/jobs/batch`, {
        method: "POST",
        credentials: "include",
        body: formData
      });

      if (!res.ok) throw new Error("Failed to start batch job");

      const data = await res.json();
      setCurrentJobId(data.job_id);
      setPollingJobId(data.job_id); // Start polling

    } catch (e) {
      console.error(e);
      toast.error("Failed to start batch job: " + (e instanceof Error ? e.message : String(e)));
      setLoading(false);
    }
  };

  const handleRunPipeline = async () => {
    if (files.length === 0) {
      toast.error("Please provide an image.");
      return;
    }

    if (files.length > 1) {
      return startBatchJob();
    }

    // Single File Mode
    if (!isAuthenticated) {
      toast.error("You must be logged in to transcribe images.");
      handleLogin();
      return;
    }

    // Create new abort controller
    abortControllerRef.current = new AbortController();

    setLoading(true);
    setResult(null);
    setPartialResults({}); // Reset partial results
    setFinalPrompt(""); // Clear old final prompt
    // Set OCR to running immediately - other stages will update via SSE
    setPipelineStatus({ ocr: 'running', correction: 'idle', rag: 'idle', llm: 'idle' });

    const formData = new FormData();
    formData.append("image", files[0]); // Use first file
    formData.append("prompt", prompt);
    formData.append("ocr_model", ocrModel);
    formData.append("correction_model", correctionModel);
    formData.append("rag_model", ragModel);
    formData.append("llm_model", llmModel);

    // Add model variants if specified
    if (ocrModelVariant.trim()) {
      formData.append("ocr_model_variant", ocrModelVariant.trim());
    }
    if (correctionModelVariant.trim()) {
      formData.append("correction_model_variant", correctionModelVariant.trim());
    }
    if (llmModelVariant.trim()) {
      formData.append("llm_model_variant", llmModelVariant.trim());
    }

    try {

      // Use streaming endpoint
      const res = await fetch(`${API_URL}/pipeline/run`, {
        method: "POST",
        body: formData,
        credentials: "include",
        signal: abortControllerRef.current.signal,
      });

      if (res.status === 401) {
        throw new Error("Authentication required. Please log in.");
      }

      if (!res.ok) throw new Error("Failed to run pipeline");

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();

      if (!reader) throw new Error("No response body");

      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // Process complete SSE events
        const lines = buffer.split('\n\n');
        buffer = lines.pop() || ''; // Keep incomplete event in buffer

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const event = JSON.parse(line.slice(6));
              console.log('SSE Event received:', event);

              // Update pipeline status and partial results based on stage
              if (event.stage === 'ocr') {
                setPipelineStatus(prev => ({ ...prev, ocr: event.status === 'failed' ? 'error' : event.status }));
                if (event.status === 'completed' || event.status === 'skipped') {
                  setPartialResults(prev => ({ ...prev, ocr_text: event.result }));
                }
              } else if (event.stage === 'ocr_chunk') {
                // Stream OCR text
                setPartialResults(prev => ({
                  ...prev,
                  ocr_text: (prev.ocr_text || '') + event.chunk
                }));
              } else if (event.stage === 'correction') {
                setPipelineStatus(prev => ({ ...prev, correction: event.status === 'failed' ? 'error' : event.status }));
                if (event.status === 'completed' || event.status === 'skipped') {
                  setPartialResults(prev => ({ ...prev, corrected_text: event.result }));
                }
              } else if (event.stage === 'correction_chunk') {
                // Stream correction text
                setPartialResults(prev => ({
                  ...prev,
                  corrected_text: (prev.corrected_text || '') + event.chunk
                }));
              } else if (event.stage === 'rag') {
                setPipelineStatus(prev => ({ ...prev, rag: event.status === 'failed' ? 'error' : event.status }));
                if (event.status === 'completed' || event.status === 'skipped') {
                  setPartialResults(prev => ({ ...prev, rag_context: event.result }));
                }
              } else if (event.stage === 'rag_chunk') {
                // Stream RAG context - store as string temporarily
                setPartialResults(prev => ({
                  ...prev,
                  rag_context: [(prev.rag_context?.[0] || '') + event.chunk]
                }));
              } else if (event.stage === 'llm') {
                setPipelineStatus(prev => ({ ...prev, llm: event.status === 'failed' ? 'error' : event.status }));
                if (event.status === 'completed' || event.status === 'skipped') {
                  // Backend sends { translation, note } object
                  const translation = typeof event.result === 'object' ? event.result.translation : event.result;
                  const note = typeof event.result === 'object' ? event.result.note : '';
                  setPartialResults(prev => ({ ...prev, translation, note }));
                }
              } else if (event.stage === 'llm_chunk') {
                // Stream parsed translation text (not raw JSON)
                setPartialResults(prev => ({
                  ...prev,
                  translation: (prev.translation || '') + event.chunk
                }));
              } else if (event.stage === 'done') {
                setResult(event.result);
                // Save final prompt for display
                if (event.result?.final_prompt) {
                  setFinalPrompt(event.result.final_prompt);
                }
              } else if (event.stage === 'saved') {
                // Translation saved, update result with ID
                setResult(prev => prev ? { ...prev, translation_id: event.translation_id } : prev);
              } else if (event.stage === 'error' || event.status === 'failed') {
                // Handle explicit error event
                const errorMsg = event.message || event.result || "Pipeline processing failed";
                console.error("Pipeline error:", errorMsg);
                toast.error(`Error: ${errorMsg}`);
                // Update status to failed for the current stage if possible, or all remaining?
                if (event.stage && event.stage !== 'error') {
                  setPipelineStatus(prev => ({ ...prev, [event.stage]: 'error' }));
                }
                // Set loading false happens in finally block. We can break loop?
                // But we want to consume stream to end usually. But if error, likely end of stream.
              }
            } catch (e) {
              console.error('Failed to parse SSE event:', e);
            }
          }
        }
      }
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        console.log('Pipeline stopped by user');
        // Reset status on abort
        setPipelineStatus({ ocr: 'idle', correction: 'idle', rag: 'idle', llm: 'idle' });
      } else {
        console.error(error);
        if (error instanceof Error && error.message.includes("Authentication required")) {
          toast.error("Session expired or invalid. Please log in again.");
          handleLogout(); // Force logout cleanup
          handleLogin(); // Redirect to login
        } else {
          toast.error("Error running pipeline. Is the backend running?");
        }
      }
    } finally {
      setLoading(false);
      abortControllerRef.current = null;
    }
  };

  const handleStopPipeline = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
  };

  // Get model options
  const ocrOptions = availableModels?.ocr || [];
  const correctionOptions = availableModels?.correction || [];
  const llmOptions = availableModels?.llm || [];

  const selectedOcrModel = ocrOptions.find(m => m.id === ocrModel);
  const selectedLlmModel = llmOptions.find(m => m.id === llmModel);

  return (
    <div
      className="min-h-screen p-6 md:p-8 relative"
      style={{
        background: `
          linear-gradient(180deg, rgba(26, 21, 16, 0.95) 0%, rgba(26, 21, 16, 0.85) 50%, rgba(26, 21, 16, 0.95) 100%),
          url('/medieval-bg.png')
        `,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
        backgroundAttachment: 'fixed',
      }}
    >
      {/* Ornate corner decorations */}
      <div className="fixed top-0 left-0 w-32 h-32 opacity-30 pointer-events-none"
        style={{
          background: 'radial-gradient(circle at top left, rgba(201, 162, 39, 0.3) 0%, transparent 70%)',
        }}
      />
      <div className="fixed bottom-0 right-0 w-32 h-32 opacity-30 pointer-events-none"
        style={{
          background: 'radial-gradient(circle at bottom right, rgba(201, 162, 39, 0.3) 0%, transparent 70%)',
        }}
      />

      <div className="relative z-10 max-w-7xl mx-auto">
        {/* Header */}
        <header className="mb-8">
          <div className="flex items-center justify-between mb-4">
            <div
              className="inline-flex items-center gap-2 px-5 py-2 rounded-sm"
              style={{
                background: 'rgba(61, 41, 20, 0.6)',
                border: '1px solid rgba(201, 162, 39, 0.3)',
              }}
            >
              <span style={{ color: '#c9a227' }}>✦</span>
              <span className="text-sm" style={{ color: '#c9a227', fontFamily: 'Cinzel, serif', letterSpacing: '0.1em' }}>
                SCRIPTORUM DIGITALE
              </span>
              <span style={{ color: '#c9a227' }}>✦</span>
            </div>

            <div className="flex items-center gap-3">
              <UserMenu
                user={user}
                onLogin={handleLogin}
                onLogout={handleLogout}
              />
            </div>
          </div>

          <div className="text-center">
            <h1
              className="text-5xl md:text-6xl font-bold mb-3 tracking-wider"
              style={{
                fontFamily: 'Cinzel, serif',
                color: '#c9a227',
                textShadow: '0 2px 20px rgba(201, 162, 39, 0.3)',
              }}
            >
              INTERPRES
            </h1>
            <p className="text-lg italic" style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
              Medieval Manuscript Transcription & Analysis
            </p>

            {/* Gold divider */}
            <div
              className="max-w-xs mx-auto mt-4 h-0.5"
              style={{ background: 'linear-gradient(90deg, transparent 0%, #c9a227 50%, transparent 100%)' }}
            />
          </div>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Input Panel */}
          <div className="lg:col-span-1 space-y-4">

            {/* Show Job Active Summary when batch is running/completed */}
            {currentJobId && batchJob ? (
              <div
                className="rounded-lg p-5"
                style={{
                  background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                  border: '1px solid rgba(201, 162, 39, 0.3)',
                  boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
                }}
              >
                <h2 className="text-lg font-semibold mb-4 flex items-center gap-2" style={{ fontFamily: 'Cinzel, serif', color: '#f5f0e6' }}>
                  <span style={{ color: '#c9a227' }}>📜</span> Batch Job Active
                </h2>
                <div className="space-y-3 text-sm text-[var(--parchment-dark)]">
                  <div className="flex justify-between">
                    <span>Status:</span>
                    <span className={`font-medium ${batchJob.status === 'completed' ? 'text-green-400' : batchJob.status === 'failed' ? 'text-red-400' : 'text-amber-400'}`}>
                      {batchJob.status.charAt(0).toUpperCase() + batchJob.status.slice(1)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Files:</span>
                    <span>{files.length} manuscripts</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Progress:</span>
                    <span>{batchJob.result?.progress?.current || batchJob.result?.items?.length || 0}/{batchJob.result?.progress?.total || files.length}</span>
                  </div>
                </div>
                {batchJob.status === 'processing' || batchJob.status === 'queued' ? (
                  <button
                    onClick={async () => {
                      // Request cancellation via backend - keep polling to see result
                      try {
                        const res = await fetch(`${API_URL}/jobs/${currentJobId}`, {
                          method: 'DELETE',
                          credentials: 'include',
                        });
                        if (res.ok) {
                          toast.warning("Cancellation requested. Job will stop after current file completes.");
                        } else {
                          const data = await res.json();
                          toast.error(data.detail || "Failed to cancel job");
                        }
                      } catch (err) {
                        console.error("Failed to cancel job:", err);
                        toast.error("Failed to cancel job");
                      }
                      // Don't clear state - keep polling to see the cancelled result
                      setLoading(false);
                    }}
                    className="w-full mt-4 py-2 rounded-lg text-sm transition-all cursor-pointer hover:bg-red-900/40"
                    style={{
                      fontFamily: 'Cinzel, serif',
                      background: 'rgba(114, 47, 55, 0.3)',
                      border: '1px solid rgba(114, 47, 55, 0.5)',
                      color: '#ef4444',
                    }}
                  >
                    ■ Stop Batch Job
                  </button>
                ) : batchJob.status === 'cancelling' ? (
                  <div className="mt-4 text-center">
                    <span className="text-amber-400 animate-pulse text-sm">Cancelling...</span>
                  </div>
                ) : batchJob.status === 'completed' || batchJob.status === 'failed' || batchJob.status === 'cancelled' ? (
                  <div className="space-y-2 mt-4">
                    <button
                      onClick={() => {
                        // Restart: keep files, just reset job ID
                        setCurrentJobId(null);
                        setPollingJobId(null);
                        setLoading(false);
                      }}
                      className="w-full py-2 rounded-lg text-sm transition-all cursor-pointer hover:bg-amber-900/30"
                      style={{
                        fontFamily: 'Cinzel, serif',
                        background: 'rgba(114, 47, 55, 0.2)',
                        border: '1px solid rgba(114, 47, 55, 0.4)',
                        color: '#c9a227',
                      }}
                    >
                      Restart Batch
                    </button>
                    <button
                      onClick={() => {
                        setCurrentJobId(null);
                        setPollingJobId(null);
                        setFiles([]);
                        setLoading(false);
                      }}
                      className="w-full py-2 rounded-lg text-sm transition-all cursor-pointer hover:bg-[var(--gold)]/20"
                      style={{
                        fontFamily: 'Cinzel, serif',
                        background: 'rgba(201, 162, 39, 0.1)',
                        border: '1px solid rgba(201, 162, 39, 0.4)',
                        color: '#c9a227',
                      }}
                    >
                      Start New Job
                    </button>
                  </div>
                ) : null}
              </div>
            ) : (
              <>
                {/* Removed Mode Toggle - Unified UI */}

                {/* Model Selection Card */}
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

                      {/* Show model input for API models (Gemini/GPT) */}
                      {getSelectedOcrModel()?.accepts_model_input && (
                        <ModelVariantInput
                          label="Model Name"
                          value={ocrModelVariant}
                          onChange={setOcrModelVariant}
                          placeholder="Enter model name"
                          defaultValue={getSelectedOcrModel()?.default_model}
                          disabled={loading}
                        />
                      )}

                      {/* Show sub-model dropdown for models with variants (TrOCR Medieval) */}
                      {getSelectedOcrModel()?.sub_models && getSelectedOcrModel()!.sub_models!.length > 0 && (
                        <SubModelSelect
                          label="Script Variant"
                          value={ocrModelVariant}
                          onChange={setOcrModelVariant}
                          options={getSelectedOcrModel()!.sub_models!}
                          disabled={loading}
                        />
                      )}

                      <SelectDropdown label="Correction Model" value={correctionModel} onChange={setCorrectionModel} options={availableModels.correction} icon="✒" disabled={loading} />

                      {/* Show sub-model dropdown for correction models with variants (ByT5) */}
                      {(getSelectedCorrectionModel()?.sub_models?.length ?? 0) > 0 && (
                        <SubModelSelect
                          label="Correction Variant"
                          value={correctionModelVariant}
                          onChange={setCorrectionModelVariant}
                          options={getSelectedCorrectionModel()!.sub_models!}
                          disabled={loading}
                        />
                      )}

                      <SelectDropdown label="RAG Retrieval" value={ragModel} onChange={setRagModel} options={availableModels.rag} icon="📚" disabled={loading} />

                      <SelectDropdown label="LLM Model" value={llmModel} onChange={setLlmModel} options={availableModels.llm} icon="🔮" disabled={loading} />

                      {/* Show model input for API LLM models */}
                      {getSelectedLlmModel()?.accepts_model_input && (
                        <ModelVariantInput
                          label="Model Name"
                          value={llmModelVariant}
                          onChange={setLlmModelVariant}
                          placeholder="Enter model name"
                          defaultValue={getSelectedLlmModel()?.default_model}
                          disabled={loading}
                        />
                      )}

                      {/* Show sub-model dropdown for LLM models (Gemini/OpenAI) */}
                      {getSelectedLlmModel()?.sub_models && getSelectedLlmModel()!.sub_models!.length > 0 && (
                        <SubModelSelect
                          label="Model Variant"
                          value={llmModelVariant}
                          onChange={setLlmModelVariant}
                          options={getSelectedLlmModel()!.sub_models!}
                          disabled={loading}
                        />
                      )}
                    </>
                  ) : (
                    <p className="text-sm italic" style={{ color: '#8b7355' }}>Loading models...</p>
                  )}
                </div>

                <PromptInput
                  prompt={prompt}
                  setPrompt={setPrompt}
                  savedPrompts={savedPrompts}
                  isAuthenticated={isAuthenticated}
                  loading={loading}
                  onPromptSaved={fetchSavedPrompts}
                />

                {/* Upload & Prompt Card */}
                <div
                  className="rounded-lg p-5"
                  style={{
                    background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                    border: '1px solid rgba(201, 162, 39, 0.3)',
                    boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
                  }}
                >
                  <ImageUpload
                    files={files}
                    setFiles={setFiles}
                    imageUrl={imageUrl}
                    setImageUrl={setImageUrl}
                    urlLoading={urlLoading}
                    setUrlLoading={setUrlLoading}
                    isDragging={isDragging}
                    setIsDragging={setIsDragging}
                  />

                  {/* Run Button */}
                  <button
                    onClick={isAuthenticated ? handleRunPipeline : handleLogin}
                    disabled={loading || files.length === 0}
                    className="w-full py-4 rounded-lg font-semibold transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                    style={{
                      fontFamily: 'Cinzel, serif',
                      letterSpacing: '0.1em',
                      background: loading
                        ? 'rgba(61, 41, 20, 0.8)'
                        : (!isAuthenticated ? 'rgba(80, 60, 40, 0.8)' : 'linear-gradient(135deg, #722f37 0%, #8b3a42 50%, #722f37 100%)'),
                      color: '#f5f0e6',
                      border: '1px solid rgba(201, 162, 39, 0.4)',
                      boxShadow: loading ? 'none' : '0 4px 15px rgba(114, 47, 55, 0.4)',
                    }}
                  >
                    {loading ? (
                      <span className="flex items-center justify-center gap-2">
                        <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                        </svg>
                        {files.length > 1 ? "Start Batch Job..." : "Processing..."}
                      </span>
                    ) : (
                      <span className="flex items-center justify-center gap-2">
                        {!isAuthenticated ? "Login to Process" : (files.length > 1 ? "Start Batch Job" : "Transcribe")} <span>{!isAuthenticated ? "🔓" : "→"}</span>
                      </span>
                    )}
                  </button>

                  {/* Stop Button (Only for single mode stream) */}
                  {loading && files.length === 1 && (
                    <button
                      onClick={handleStopPipeline}
                      disabled={!loading}
                      className="w-full py-3 mt-2 rounded-lg font-semibold transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                      style={{
                        fontFamily: 'Cinzel, serif',
                        letterSpacing: '0.1em',
                        background: loading
                          ? 'rgba(114, 47, 55, 0.6)'
                          : 'rgba(61, 41, 20, 0.4)',
                        color: '#f5f0e6',
                        border: '1px solid rgba(114, 47, 55, 0.4)',
                      }}
                    >
                      <span className="flex items-center justify-center gap-2">
                        ■ STOP
                      </span>
                    </button>
                  )}
                </div>
              </>
            )}
          </div>

          {/* Results Panel */}
          <div className="lg:col-span-2 space-y-4">

            {/* Batch Job Progress */}
            {isBatchMode && currentJobId && batchJob && (
              <BatchProgressPanel
                job={batchJob}
                files={files}
                onReset={() => {
                  setCurrentJobId(null);
                  setPollingJobId(null);
                  setFiles([]);
                  setLoading(false);
                }}
              />
            )}

            {!isBatchMode && (
              <>
                <PipelineStage
                  title="OCR Extraction"
                  stepNumber={1}
                  status={pipelineStatus.ocr}
                  output={partialResults.ocr_text || (pipelineStatus.ocr === 'running' ? '...' : result?.ocr_text)}
                />
                <PipelineStage
                  title="Text Correction"
                  stepNumber={2}
                  status={pipelineStatus.correction}
                  output={correctionModel === "skip" && (partialResults.corrected_text || result) ? "(Skipped)" : (partialResults.corrected_text || (pipelineStatus.correction === 'running' ? '...' : result?.corrected_text))}
                />
                <PipelineStage
                  title="RAG Retrieval"
                  stepNumber={3}
                  status={pipelineStatus.rag}
                  output={Array.isArray(partialResults.rag_context) ? partialResults.rag_context.join('\n\n') : (partialResults.rag_context || (pipelineStatus.rag === 'running' ? '...' : (Array.isArray(result?.rag_context) ? result?.rag_context.join('\n\n') : result?.rag_context)))}
                />
                <PipelineStage
                  title="LLM Translation"
                  stepNumber={4}
                  status={pipelineStatus.llm}
                  output={partialResults.translation || (pipelineStatus.llm === 'running' ? '...' : result?.translation)}
                />

                {/* Translator Note */}
                {(partialResults.note || result?.note) && (
                  <div className="mt-4 p-4 rounded-lg bg-[var(--deep-brown)] border border-[var(--gold)]/20 shadow-inner">
                    <h4 className="text-sm text-[var(--gold)]/80 mb-2 flex items-center gap-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                      <span>💡</span> Translator&apos;s Note
                    </h4>
                    <div className="text-sm text-[var(--parchment-dark)] italic" style={{ fontFamily: "var(--font-cormorant), serif" }}>
                      <ReactMarkdown>
                        {(partialResults.note || result?.note)!}
                      </ReactMarkdown>
                    </div>
                  </div>
                )}

                {/* Final Prompt Display - Show complete prompt with RAG context */}
                {finalPrompt && (
                  <div className="mt-6 p-6 bg-white dark:bg-gray-800 rounded-lg border-2 border-amber-600/30">
                    <h3 className="text-xl font-semibold mb-3 text-amber-800 dark:text-amber-200">
                      Final Prompt (with RAG Context)
                    </h3>
                    <div className="prose prose-sm dark:prose-invert max-w-none">
                      <ReactMarkdown>{finalPrompt}</ReactMarkdown>
                    </div>
                  </div>
                )}
              </>
            )}

          </div>
        </div>

        {/* Footer */}
        <footer className="mt-10 text-center text-sm italic" style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
          © Anno Domini MMXXVI Interpres. BSc Thesis Project.
        </footer>
      </div>

      {/* API Key Settings Modal */}
      {user && (
        <ApiKeyModal
          isOpen={showSettings}
          onClose={() => setShowSettings(false)}
          savedKeys={user.api_keys}
          onKeysUpdated={fetchUser}
        />
      )}
    </div>
  );
}
