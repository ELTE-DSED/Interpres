"use client";

import { useState, useEffect, useCallback, useRef, useMemo } from "react";
import { toast } from "sonner";
import PipelineStage from "@/components/PipelineStage";
import UserMenu from "@/components/UserMenu";
import BatchProgressPanel from "@/components/BatchProgressPanel";
import ModelConfigPanel from "@/components/ModelConfigPanel";
import { ImageUpload } from "@/components/ImageUpload";
import { PromptInput } from "@/components/PromptInput";
import ReactMarkdown from "react-markdown";
import { authFetch } from "@/lib/auth";
import { useUser, useJobPolling } from "@/lib/hooks";
import PageHeader from "@/components/PageHeader";

import {
  PipelineResult,
  AvailableModels,
  SavedPrompt,
  PipelineStatus,
  PartialResults,
  Collection,
  API_URL,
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

  // Auth (delegated to useUser hook, custom handleSignIn below)
  const { user, isAuthenticated, handleSignOut } = useUser();

  // Saved prompts for picker
  const [savedPrompts, setSavedPrompts] = useState<SavedPrompt[]>([]);

  // Collections state for RAG model
  const [collections, setCollections] = useState<Collection[]>([]);
  const [selectedCollections, setSelectedCollections] = useState<string[]>([]);

  // Abort controller for stopping requests
  const abortControllerRef = useRef<AbortController | null>(null);

  // Track the files used for the currently active/last run to detect manual changes
  const lastRunFilesRef = useRef<string[]>([]);

  // Poll for job status if we have a job ID
  const { job: batchJob, setJobId: setPollingJobId } = useJobPolling(currentJobId);

  // Derived mode state
  const isBatchMode = files.length > 1 || batchJob?.result_json?.items;

  // Clean URL params on mount (e.g. after OAuth redirect)
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.has("error")) {
      console.error("OAuth error:", urlParams.get("error"));
    }
    if (window.location.search) {
      window.history.replaceState({}, "", "/scriptorium");
    }
  }, []);

  // Fetch available models
  useEffect(() => {
    authFetch(`${API_URL}/models`)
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

  const fetchSavedPrompts = useCallback(() => {
    if (user) {
      authFetch(`${API_URL}/prompts`)
        .then(res => res.json())
        .then(data => setSavedPrompts(data.prompts || []))
        .catch(() => setSavedPrompts([]));
    } else {
      setSavedPrompts([]);
    }
  }, [user]);

  const fetchCollections = useCallback(() => {
    if (user) {
      authFetch(`${API_URL}/api/collections/`)
        .then(res => res.json())
        .then(data => {
          const enabledCollections = data.filter((c: Collection) => c.is_enabled);
          setCollections(enabledCollections);
          setSelectedCollections(prev => prev.length === 0 ? enabledCollections.map((c: Collection) => c.id) : prev);
        })
        .catch(err => console.error("Failed to fetch collections:", err));
    } else {
      setCollections([]);
      setSelectedCollections([]);
    }
  }, [user]);

  useEffect(() => {
    fetchSavedPrompts();
    fetchCollections();
  }, [fetchSavedPrompts, fetchCollections]);

  // Reset job results if files change *after* a previous run is finished
  useEffect(() => {
    if (currentJobId && !loading) {
      const getFileSignature = (f: File) => `${f.name}:${f.size}:${f.lastModified}`;
      const currentSignatures = files.map(getFileSignature).sort();
      const lastRunSignatures = [...lastRunFilesRef.current].sort();
      const filesHaveChanged =
        currentSignatures.length !== lastRunSignatures.length ||
        !currentSignatures.every((sig, i) => sig === lastRunSignatures[i]);

      // If we have a finished job (completed/failed/cancelled), clear it *only* when the files actually change
      if (['completed', 'failed', 'cancelled'].includes(batchJob?.status || '') && filesHaveChanged) {
        setCurrentJobId(null);
        setPollingJobId(null);
        setResult(null);
        setPartialResults({});
        setPipelineStatus({ ocr: 'idle', correction: 'idle', rag: 'idle', llm: 'idle' });
        lastRunFilesRef.current = [];
      }
    }
  }, [files, loading, batchJob?.status, currentJobId, setPollingJobId]);

  // Effect to update pipeline stage results from single file background job
  useEffect(() => {
    // If SSE is active and job isn't in a terminal state, let SSE handle updates
    if (abortControllerRef.current && !['failed', 'completed', 'cancelled'].includes(batchJob?.status || '')) return;
    if (batchJob && !isBatchMode) {
      if (batchJob.status === "completed") {
        const pResult = batchJob.result_json?.pipeline_result;
        if (pResult) {
          setResult(pResult);
          setPartialResults({
            ocr_text: pResult.ocr_text,
            corrected_text: pResult.corrected_text,
            rag_context: pResult.rag_context,
            translation: pResult.translation,
            note: pResult.note,
          });
          setPipelineStatus({ ocr: "completed", correction: "completed", rag: "completed", llm: "completed" });
        }
        setLoading(false);
      } else if (batchJob.status === "failed") {
        // Abort SSE immediately so it doesn't fire a duplicate error toast
        abortControllerRef.current?.abort();
        abortControllerRef.current = null;
        console.error("Pipeline failed:", batchJob.result_json?.error);
        toast.error(batchJob.result_json?.error || "Pipeline failed. Please try again.", { id: 'pipeline-error-toast' });
        setPipelineStatus(prev => {
          const serverStatus = (batchJob.result_json?.pipeline_status || {}) as Partial<PipelineStatus>;
          const markError = (s: string | undefined) => (s === 'completed' || s === 'skipped') ? s : 'error';
          return {
            ocr: serverStatus.ocr || markError(prev.ocr),
            correction: serverStatus.correction || markError(prev.correction),
            rag: serverStatus.rag || markError(prev.rag),
            llm: serverStatus.llm || markError(prev.llm),
          } as PipelineStatus;
        });
        setLoading(false);
      } else if (batchJob.status === "cancelled") {
        abortControllerRef.current?.abort();
        abortControllerRef.current = null;
        toast.success("Pipeline cancelled.", { id: 'pipeline-cancel-toast' });
        setPipelineStatus(prev => {
          const serverStatus = (batchJob.result_json?.pipeline_status || {}) as Partial<PipelineStatus>;
          const markCancelled = (s: string | undefined) => (s === 'completed' || s === 'skipped') ? s : 'cancelled';
          return {
            ocr: serverStatus.ocr || markCancelled(prev.ocr),
            correction: serverStatus.correction || markCancelled(prev.correction),
            rag: serverStatus.rag || markCancelled(prev.rag),
            llm: serverStatus.llm || markCancelled(prev.llm),
          } as PipelineStatus;
        });
        setLoading(false);
      } else if (batchJob.status === "processing" || batchJob.status === "queued") {
        if (batchJob.result_json?.pipeline_status) {
          setPipelineStatus(batchJob.result_json.pipeline_status);
        } else {
          setPipelineStatus(prev => {
            if (prev.ocr !== 'idle' || prev.correction !== 'idle' || prev.rag !== 'idle' || prev.llm !== 'idle') {
              return prev;
            }
            return { ocr: "running", correction: "idle", rag: "idle", llm: "idle" };
          });
        }
        if (batchJob.result_json?.partial_results) {
          setPartialResults(batchJob.result_json.partial_results);
        }
      }
    }
  }, [batchJob, isBatchMode]);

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
          if (settings.selectedCollections) setSelectedCollections(settings.selectedCollections);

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

  const handleSignIn = () => {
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
      hasFiles: files.length > 0,
      selectedCollections
    };
    sessionStorage.setItem('pending_settings', JSON.stringify(settings));
    window.location.href = `${API_URL}/auth/login`;
  };

  // Memoized model lookups (replaces getSelected*Model() functions)
  const selectedOcrModel = useMemo(() => availableModels?.ocr.find(m => m.id === ocrModel), [availableModels, ocrModel]);
  const selectedCorrectionModel = useMemo(() => availableModels?.correction.find(m => m.id === correctionModel), [availableModels, correctionModel]);
  const selectedLlmModel = useMemo(() => availableModels?.llm.find(m => m.id === llmModel), [availableModels, llmModel]);

  // Pipeline combination validation
  const pipelineValidation = useMemo(() => {
    const ocrActive = ocrModel !== 'skip';
    const correctionActive = correctionModel !== 'skip';
    const ragActive = ragModel !== 'skip';
    const llmActive = llmModel !== 'skip';

    if (!llmActive) return { valid: false, message: 'LLM is required for all pipelines.' };
    if ((correctionActive || ragActive) && !ocrActive) return { valid: false, message: 'OCR is required when Correction or RAG is enabled.' };
    if (ragActive && selectedCollections.length === 0) {
      if (!isAuthenticated) return { valid: true, message: 'Sign in to select RAG collections.' };
      return { valid: false, message: 'At least one collection must be selected when RAG is enabled.' };
    }
    return { valid: true, message: '' };
  }, [ocrModel, correctionModel, ragModel, llmModel, selectedCollections, isAuthenticated]);

  // Reset variant when model changes
  useEffect(() => {
    if (selectedOcrModel?.default_model) {
      setOcrModelVariant(selectedOcrModel.default_model);
    } else if (selectedOcrModel?.sub_models?.length) {
      setOcrModelVariant(selectedOcrModel.sub_models[0].id);
    } else {
      setOcrModelVariant("");
    }
  }, [selectedOcrModel]);

  useEffect(() => {
    if (selectedCorrectionModel?.default_model) {
      setCorrectionModelVariant(selectedCorrectionModel.default_model);
    } else if (selectedCorrectionModel?.sub_models?.length) {
      setCorrectionModelVariant(selectedCorrectionModel.sub_models[0].id);
    } else {
      setCorrectionModelVariant("");
    }
  }, [selectedCorrectionModel]);

  useEffect(() => {
    if (selectedLlmModel?.default_model) {
      setLlmModelVariant(selectedLlmModel.default_model);
    } else {
      setLlmModelVariant("");
    }
  }, [selectedLlmModel]);

  // Shared helper: append model selection fields to FormData
  const appendModelFields = (formData: FormData) => {
    formData.append("prompt", prompt);
    formData.append("ocr_model", ocrModel);
    formData.append("correction_model", correctionModel);
    formData.append("rag_model", ragModel);
    formData.append("llm_model", llmModel);
    if (ocrModelVariant.trim()) formData.append("ocr_model_variant", ocrModelVariant.trim());
    if (correctionModelVariant.trim()) formData.append("correction_model_variant", correctionModelVariant.trim());
    if (llmModelVariant.trim()) formData.append("llm_model_variant", llmModelVariant.trim());

    // Map selected IDs back to collection_keys for the backend
    const selectedKeys = collections
      .filter(c => selectedCollections.includes(c.id))
      .map(c => c.collection_key);
    formData.append("collection_names", JSON.stringify(selectedKeys));
  };


  const startBatchJob = async () => {
    if (!files || files.length === 0) {
      toast.error("Please select files to upload.");
      return;
    }
    if (!isAuthenticated) {
      toast.error("You must be logged in to use batch mode.");
      handleSignIn();
      return;
    }

    setLoading(true);
    setCurrentJobId(null);
    setPollingJobId(null);
    setResult(null);
    setPartialResults({});

    const formData = new FormData();
    files.forEach(f => formData.append("files", f));
    appendModelFields(formData);

    try {
      const res = await authFetch(`${API_URL}/jobs/batch`, {
        method: "POST",
        body: formData
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to start batch job");
      }

      const data = await res.json();
      lastRunFilesRef.current = files.map(f => `${f.name}:${f.size}:${f.lastModified}`);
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
      toast.error("You must be signed in to transcribe images.");
      handleSignIn();
      return;
    }

    // Create new abort controller (only controls SSE read, NOT the pipeline itself)
    abortControllerRef.current = new AbortController();

    setLoading(true);
    setCurrentJobId(null);
    setPollingJobId(null);
    setResult(null);
    setPartialResults({});
    setPipelineStatus({ ocr: 'running', correction: 'idle', rag: 'idle', llm: 'idle' });

    const formData = new FormData();
    formData.append("image", files[0]);
    appendModelFields(formData);

    try {
      // Step 1: Start the pipeline as a background job
      const startRes = await authFetch(`${API_URL}/pipeline/start`, {
        method: "POST",
        body: formData,
      });

      if (startRes.status === 401) {
        throw new Error("Authentication required. Please sign in.");
      }
      if (!startRes.ok) {
        const errData = await startRes.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to start pipeline");
      }

      const { job_id } = await startRes.json();
      lastRunFilesRef.current = files.map(f => `${f.name}:${f.size}:${f.lastModified}`);
      setCurrentJobId(job_id);
      setPollingJobId(job_id); // DB polling fallback (works even if SSE disconnects)

      // Step 2: Connect to SSE stream for live word-by-word updates
      const sseRes = await authFetch(`${API_URL}/pipeline/stream/${job_id}`, {
        signal: abortControllerRef.current.signal,
      });

      if (!sseRes.ok) {
        // SSE failed to connect — fall back to DB polling only
        console.warn("SSE stream unavailable, falling back to DB polling");
        return;
      }

      const reader = sseRes.body?.getReader();
      const decoder = new TextDecoder();
      if (!reader) return;

      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split('\n\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const event = JSON.parse(line.slice(6));
              const { stage, status, result, chunk, message } = event;

              // Stage status updates
              const stageStatusHandlers: Record<string, () => void> = {
                ocr: () => {
                  setPipelineStatus(prev => ({ ...prev, ocr: status }));
                  if (status === 'completed' || status === 'skipped') {
                    setPartialResults(prev => ({ ...prev, ocr_text: result }));
                  }
                },
                correction: () => {
                  setPipelineStatus(prev => ({ ...prev, correction: status }));
                  if (status === 'completed' || status === 'skipped') {
                    setPartialResults(prev => ({ ...prev, corrected_text: result }));
                  }
                },
                rag: () => {
                  setPipelineStatus(prev => ({ ...prev, rag: status }));
                  if (status === 'completed' || status === 'skipped') {
                    setPartialResults(prev => ({ ...prev, rag_context: result }));
                  }
                },
                llm: () => {
                  setPipelineStatus(prev => ({ ...prev, llm: status }));
                  if (status === 'completed' || status === 'skipped') {
                    const translation = typeof result === 'object' ? result.translation : result;
                    const note = typeof result === 'object' ? result.note : '';
                    setPartialResults(prev => ({ ...prev, translation, note }));
                  }
                },
              };

              // Chunk streaming handlers
              const chunkHandlers: Record<string, () => void> = {
                ocr_chunk: () => setPartialResults(prev => ({ ...prev, ocr_text: (prev.ocr_text || '') + chunk })),
                correction_chunk: () => setPartialResults(prev => ({ ...prev, corrected_text: (prev.corrected_text || '') + chunk })),
                rag_chunk: () => setPartialResults(prev => ({ ...prev, rag_context: [(prev.rag_context?.[0] || '') + chunk] })),
                llm_chunk: () => setPartialResults(prev => ({ ...prev, translation: (prev.translation || '') + chunk })),
              };

              // Terminal event handlers
              if (stage === 'done') {
                setResult(result);
                setLoading(false);
              } else if (stage === 'error') {
                setPipelineStatus(prev => ({
                  ocr: (prev.ocr === 'completed' || prev.ocr === 'skipped') ? prev.ocr : 'error',
                  correction: (prev.correction === 'completed' || prev.correction === 'skipped') ? prev.correction : 'error',
                  rag: (prev.rag === 'completed' || prev.rag === 'skipped') ? prev.rag : 'error',
                  llm: (prev.llm === 'completed' || prev.llm === 'skipped') ? prev.llm : 'error'
                }));
                console.error("Pipeline error:", message);
                toast.error(message || "Pipeline failed. Please try again.", { id: 'pipeline-error-toast' });
                setLoading(false);
              } else if (stageStatusHandlers[stage]) {
                stageStatusHandlers[stage]();
              } else if (chunkHandlers[stage]) {
                chunkHandlers[stage]();
              }
            } catch (e) {
              console.error("Error parsing SSE:", e, line);
            }
          }
        }
      }
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        // User navigated away or manually stopped — pipeline keeps running in background
        console.log('SSE stream disconnected (pipeline continues in background)');
      } else {
        console.error(error);
        if (error instanceof Error && error.message.includes("Authentication required")) {
          toast.error("Session expired or invalid. Please sign in again.");
          handleSignOut();
          handleSignIn();
        } else {
          toast.error("Error starting pipeline. Is the backend running?");
        }
        setLoading(false);
      }
    } finally {
      abortControllerRef.current = null;
    }
  };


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
            <PageHeader title="SCRIPTORUM DIGITALE" />

            <div className="flex items-center gap-3">
              <UserMenu />
            </div>
          </div>

          <div className="text-center mb-12">
            <h1
              className="text-5xl md:text-6xl font-bold mb-3 tracking-wider"
              style={{
                fontFamily: "var(--font-cinzel), 'Cinzel', serif",
                color: '#c9a227',
                textShadow: '0 2px 20px rgba(201, 162, 39, 0.3)',
              }}
            >
              INTERPRES
            </h1>
            <p className="text-lg md:text-xl italic" style={{ color: 'var(--parchment-mid)', fontFamily: "var(--font-cormorant), serif" }}>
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
            {currentJobId && batchJob && isBatchMode ? (
              <div
                className="rounded-lg p-5"
                style={{
                  background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                  border: '1px solid rgba(201, 162, 39, 0.3)',
                  boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
                }}
              >
                <h2 className="text-lg font-semibold mb-4 flex items-center gap-2" style={{ fontFamily: 'Cinzel, serif', color: '#f5f0e6' }}>
                  Batch Job Active
                </h2>
                <div className="space-y-3 text-sm text-[var(--parchment-dark)]">
                  <div className="flex justify-between">
                    <span>Status:</span>
                    <span className={`font-medium ${batchJob.status === 'completed' ? 'text-green-400' : batchJob.status === 'failed' ? 'text-red-400' : 'text-amber-400'}`}>
                      {batchJob.status.charAt(0).toUpperCase() + batchJob.status.slice(1)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Progress:</span>
                    <span>{batchJob.result_json?.progress?.current || batchJob.result_json?.items?.length || 0}/{batchJob.result_json?.progress?.total || 0}</span>
                  </div>
                </div>
                {batchJob.status === 'processing' || batchJob.status === 'queued' ? (
                  <button
                    onClick={async () => {
                      try {
                        const cancelRes = await authFetch(`${API_URL}/jobs/${currentJobId}/cancel`, { method: 'POST' });
                        if (cancelRes.ok) {
                          toast.success("Cancelling job...");
                        } else {
                          const err = await cancelRes.json().catch(() => ({}));
                          toast.error(err.detail || "Failed to cancel job");
                        }
                      } catch {
                        toast.error("Failed to cancel job");
                      }
                      abortControllerRef.current?.abort();
                      abortControllerRef.current = null;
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
                      Start New Batch
                    </button>
                  </div>
                ) : null}
              </div>
            ) : (
              <>
                {/* Removed Mode Toggle - Unified UI */}

                {availableModels ? (
                  <ModelConfigPanel
                    availableModels={availableModels}
                    loading={loading}
                    ocrModel={ocrModel} setOcrModel={setOcrModel}
                    correctionModel={correctionModel} setCorrectionModel={setCorrectionModel}
                    ragModel={ragModel} setRagModel={setRagModel}
                    llmModel={llmModel} setLlmModel={setLlmModel}
                    ocrModelVariant={ocrModelVariant} setOcrModelVariant={setOcrModelVariant}
                    correctionModelVariant={correctionModelVariant} setCorrectionModelVariant={setCorrectionModelVariant}
                    llmModelVariant={llmModelVariant} setLlmModelVariant={setLlmModelVariant}
                    selectedOcrModel={selectedOcrModel}
                    selectedCorrectionModel={selectedCorrectionModel}
                    selectedLlmModel={selectedLlmModel}
                    collections={collections}
                    selectedCollections={selectedCollections}
                    setSelectedCollections={setSelectedCollections}
                  />
                ) : (
                  <div
                    className="rounded-lg p-5"
                    style={{
                      background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                      border: '1px solid rgba(201, 162, 39, 0.3)',
                      boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
                    }}
                  >
                    <p className="text-sm italic" style={{ color: '#8b7355' }}>Loading models...</p>
                  </div>
                )}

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
                    disabled={loading}
                  />

                  {/* Pipeline validation hint */}
                  {!pipelineValidation.valid && (
                    <p className="text-sm text-red-400 mb-2 text-center">{pipelineValidation.message}</p>
                  )}

                  {/* Run Button */}
                  <button
                    onClick={isAuthenticated ? handleRunPipeline : handleSignIn}
                    disabled={loading || files.length === 0 || !pipelineValidation.valid}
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
                        {!isAuthenticated ? "Sign In to Process" : (files.length > 1 ? "Start Batch Job" : "Transcribe")} <span>{!isAuthenticated ? "🔓" : "→"}</span>
                      </span>
                    )}
                  </button>

                  {/* Cancel button — visible while pipeline is running */}
                  {loading && currentJobId && !isBatchMode && (
                    <button
                      onClick={async () => {
                        try {
                          const cancelRes = await authFetch(`${API_URL}/jobs/${currentJobId}/cancel`, { method: 'POST' });
                          if (cancelRes.ok) {
                            toast.success("Cancelling pipeline...");
                          } else {
                            const err = await cancelRes.json().catch(() => ({}));
                            toast.error(err.detail || "Failed to cancel");
                          }
                        } catch {
                          toast.error("Failed to cancel");
                        }
                        abortControllerRef.current?.abort();
                        abortControllerRef.current = null;
                        setLoading(false);
                      }}
                      className="w-full mt-3 py-2 rounded-lg text-sm transition-all cursor-pointer hover:bg-red-900/40"
                      style={{
                        fontFamily: 'Cinzel, serif',
                        background: 'rgba(114, 47, 55, 0.3)',
                        border: '1px solid rgba(114, 47, 55, 0.5)',
                        color: '#ef4444',
                      }}
                    >
                      Cancel Pipeline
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
                  <div className="mt-4 p-5 rounded-lg bg-[var(--deep-brown)] border border-[var(--gold)]/20 shadow-inner">
                    <h4 className="text-sm text-[var(--gold)] mb-3 flex items-center gap-2" style={{ fontFamily: "var(--font-cinzel), serif" }}>
                      <span>💡</span> Translator&apos;s Note
                    </h4>
                    <div className="text-sm italic leading-relaxed" style={{ color: '#d4c5a9', fontFamily: "var(--font-cormorant), serif", fontSize: '15px' }}>
                      <ReactMarkdown>
                        {(partialResults.note || result?.note)!}
                      </ReactMarkdown>
                    </div>
                  </div>
                )}
              </>
            )}

          </div>
        </div>


      </div>
    </div>
  );
}
