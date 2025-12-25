"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import PipelineStage from "@/components/PipelineStage";
import UserMenu from "@/components/UserMenu";
import ApiKeyModal from "@/components/ApiKeyModal";

interface PipelineResult {
  ocr_text: string;
  corrected_text: string;
  rag_context: string[];
  llm_response: string;
}

interface SubModel {
  id: string;
  name: string;
}

interface ModelOption {
  id: string;
  name: string;
  description: string;
  accepts_model_input?: boolean;
  default_model?: string;
  sub_models?: SubModel[];
}

interface AvailableModels {
  ocr: ModelOption[];
  correction: ModelOption[];
  llm: ModelOption[];
}

interface User {
  id: string;
  email: string;
  name?: string;
  picture?: string;
  api_keys: Record<string, boolean>;
}

const API_URL = "http://localhost:8001";

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PipelineResult | null>(null);

  const [availableModels, setAvailableModels] = useState<AvailableModels | null>(null);
  const [ocrModel, setOcrModel] = useState("paddleocr");
  const [correctionModel, setCorrectionModel] = useState("skip");
  const [llmModel, setLlmModel] = useState("local-llm");

  // Model variant inputs for API models and sub-models
  const [ocrModelVariant, setOcrModelVariant] = useState("");
  const [llmModelVariant, setLlmModelVariant] = useState("");

  // Auth state
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [showSettings, setShowSettings] = useState(false);

  // Check for token in URL (from OAuth callback) or localStorage
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const urlToken = urlParams.get("token");

    if (urlToken) {
      setToken(urlToken);
      localStorage.setItem("auth_token", urlToken);
      // Clean URL
      window.history.replaceState({}, "", "/");
    } else {
      const savedToken = localStorage.getItem("auth_token");
      if (savedToken) {
        setToken(savedToken);
      }
    }
  }, []);

  // Fetch user info
  const fetchUser = useCallback(() => {
    if (token) {
      fetch(`${API_URL}/auth/me`, {
        headers: { "Authorization": `Bearer ${token}` }
      })
        .then(res => res.ok ? res.json() : Promise.reject())
        .then(data => setUser(data))
        .catch(() => {
          setToken(null);
          setUser(null);
          localStorage.removeItem("auth_token");
        });
    }
  }, [token]);

  useEffect(() => { fetchUser(); }, [fetchUser]);

  // Fetch available models
  useEffect(() => {
    fetch(`${API_URL}/models`)
      .then(res => res.json())
      .then(data => setAvailableModels(data))
      .catch(err => console.error("Failed to fetch models:", err));
  }, []);

  const handleLogin = () => {
    window.location.href = `${API_URL}/auth/login`;
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    localStorage.removeItem("auth_token");
  };

  // Check if selected model accepts model input or has sub-models
  const getSelectedOcrModel = () => availableModels?.ocr.find(m => m.id === ocrModel);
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
    const selectedLlm = getSelectedLlmModel();
    if (selectedLlm?.default_model) {
      setLlmModelVariant(selectedLlm.default_model);
    } else {
      setLlmModelVariant("");
    }
  }, [llmModel, availableModels]);

  const handleRunPipeline = async () => {
    if (!file) {
      alert("Please provide an image.");
      return;
    }
    if (llmModel !== "skip" && !prompt) {
      alert("Please provide a prompt for translation.");
      return;
    }

    setLoading(true);
    setResult(null);

    const formData = new FormData();
    formData.append("image", file);
    formData.append("prompt", llmModel === "skip" ? "" : prompt);
    formData.append("ocr_model", ocrModel);
    formData.append("correction_model", correctionModel);
    formData.append("llm_model", llmModel);

    // Add model variants if specified
    if (ocrModelVariant.trim()) {
      formData.append("ocr_model_variant", ocrModelVariant.trim());
    }
    if (llmModelVariant.trim()) {
      formData.append("llm_model_variant", llmModelVariant.trim());
    }

    try {
      const headers: Record<string, string> = {};
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }

      const res = await fetch(`${API_URL}/pipeline/run`, {
        method: "POST",
        body: formData,
        headers,
      });

      if (!res.ok) throw new Error("Failed to run pipeline");
      const data = await res.json();
      setResult(data);
    } catch (error) {
      console.error(error);
      alert("Error running pipeline. Is the backend running?");
    } finally {
      setLoading(false);
    }
  };

  const SelectDropdown = ({
    label,
    value,
    onChange,
    options,
    icon
  }: {
    label: string;
    value: string;
    onChange: (v: string) => void;
    options: ModelOption[];
    icon: string;
  }) => (
    <div className="mb-4">
      <label className="flex items-center gap-2 mb-2 text-sm font-medium" style={{ color: '#c9a227', fontFamily: 'Cinzel, serif' }}>
        <span>{icon}</span> {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-4 py-3 rounded-lg text-sm focus:outline-none cursor-pointer appearance-none"
        style={{
          background: 'rgba(61, 41, 20, 0.8)',
          border: '1px solid rgba(201, 162, 39, 0.4)',
          color: '#f5f0e6',
          fontFamily: 'Cormorant Garamond, serif',
          backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%23c9a227'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E")`,
          backgroundRepeat: 'no-repeat',
          backgroundPosition: 'right 12px center',
          backgroundSize: '20px',
        }}
      >
        {options.map(opt => (
          <option key={opt.id} value={opt.id} style={{ background: '#3d2914' }}>
            {opt.name}
          </option>
        ))}
      </select>
    </div>
  );

  const ModelVariantInput = ({
    label,
    value,
    onChange,
    placeholder,
    defaultValue,
  }: {
    label: string;
    value: string;
    onChange: (v: string) => void;
    placeholder: string;
    defaultValue?: string;
  }) => (
    <div className="mb-4 ml-4 pl-4" style={{ borderLeft: '2px solid rgba(201, 162, 39, 0.3)' }}>
      <label className="flex items-center gap-2 mb-2 text-xs font-medium" style={{ color: '#8b7355', fontFamily: 'Cinzel, serif' }}>
        {label}
        {defaultValue && (
          <span className="text-xs" style={{ color: '#6b5a45' }}>
            (default: {defaultValue})
          </span>
        )}
      </label>
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="w-full px-3 py-2 rounded-lg text-sm focus:outline-none"
        style={{
          background: 'rgba(26, 21, 16, 0.6)',
          border: '1px solid rgba(201, 162, 39, 0.3)',
          color: '#f5f0e6',
          fontFamily: 'Cormorant Garamond, serif',
        }}
      />
    </div>
  );

  const SubModelSelect = ({
    label,
    value,
    onChange,
    options,
  }: {
    label: string;
    value: string;
    onChange: (v: string) => void;
    options: SubModel[];
  }) => (
    <div className="mb-4 ml-4 pl-4" style={{ borderLeft: '2px solid rgba(201, 162, 39, 0.3)' }}>
      <label className="flex items-center gap-2 mb-2 text-xs font-medium" style={{ color: '#8b7355', fontFamily: 'Cinzel, serif' }}>
        {label}
      </label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-2 rounded-lg text-sm focus:outline-none cursor-pointer appearance-none"
        style={{
          background: 'rgba(26, 21, 16, 0.6)',
          border: '1px solid rgba(201, 162, 39, 0.3)',
          color: '#f5f0e6',
          fontFamily: 'Cormorant Garamond, serif',
          backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%23c9a227'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E")`,
          backgroundRepeat: 'no-repeat',
          backgroundPosition: 'right 8px center',
          backgroundSize: '16px',
        }}
      >
        {options.map(opt => (
          <option key={opt.id} value={opt.id} style={{ background: '#3d2914' }}>
            {opt.name}
          </option>
        ))}
      </select>
    </div>
  );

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
              <Link
                href="/history"
                className="px-3 py-1.5 rounded-lg text-sm transition-all duration-300 hover:scale-105"
                style={{
                  background: 'rgba(201, 162, 39, 0.15)',
                  border: '1px solid rgba(201, 162, 39, 0.3)',
                  color: '#c9a227',
                  fontFamily: 'Cinzel, serif',
                }}
              >
                History
              </Link>
              <UserMenu user={user} onLogin={handleLogin} onLogout={handleLogout} onOpenSettings={() => setShowSettings(true)} />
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
                  <SelectDropdown label="OCR Model" value={ocrModel} onChange={setOcrModel} options={availableModels.ocr} icon="📜" />

                  {/* Show model input for API models (Gemini/GPT) */}
                  {getSelectedOcrModel()?.accepts_model_input && (
                    <ModelVariantInput
                      label="Model Name"
                      value={ocrModelVariant}
                      onChange={setOcrModelVariant}
                      placeholder="Enter model name"
                      defaultValue={getSelectedOcrModel()?.default_model}
                    />
                  )}

                  {/* Show sub-model dropdown for models with variants (TrOCR Medieval) */}
                  {getSelectedOcrModel()?.sub_models && getSelectedOcrModel()!.sub_models!.length > 0 && (
                    <SubModelSelect
                      label="Script Variant"
                      value={ocrModelVariant}
                      onChange={setOcrModelVariant}
                      options={getSelectedOcrModel()!.sub_models!}
                    />
                  )}

                  <SelectDropdown label="Correction Model" value={correctionModel} onChange={setCorrectionModel} options={availableModels.correction} icon="✒" />

                  <SelectDropdown label="LLM Model" value={llmModel} onChange={setLlmModel} options={availableModels.llm} icon="🔮" />

                  {/* Show model input for API LLM models */}
                  {getSelectedLlmModel()?.accepts_model_input && (
                    <ModelVariantInput
                      label="Model Name"
                      value={llmModelVariant}
                      onChange={setLlmModelVariant}
                      placeholder="Enter model name"
                      defaultValue={getSelectedLlmModel()?.default_model}
                    />
                  )}
                </>
              ) : (
                <p className="text-sm italic" style={{ color: '#8b7355' }}>Loading models...</p>
              )}
            </div>

            {/* Upload & Prompt Card */}
            <div
              className="rounded-lg p-5"
              style={{
                background: 'linear-gradient(135deg, rgba(61, 41, 20, 0.9) 0%, rgba(43, 24, 16, 0.9) 100%)',
                border: '1px solid rgba(201, 162, 39, 0.3)',
                boxShadow: '0 4px 20px rgba(0, 0, 0, 0.4)',
              }}
            >
              {/* Upload Section */}
              <div className="mb-5">
                <label className="flex items-center gap-2 mb-3 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                  <span>📜</span> Upload Manuscript
                </label>

                <label
                  className="flex flex-col items-center justify-center w-full h-28 rounded-lg cursor-pointer transition-all"
                  style={{
                    background: 'rgba(26, 21, 16, 0.6)',
                    border: '2px dashed rgba(201, 162, 39, 0.4)',
                  }}
                >
                  <div className="flex flex-col items-center justify-center py-4">
                    <span className="text-3xl mb-2" style={{ color: '#8b7355' }}>📄</span>
                    <p className="text-sm" style={{ color: file ? '#c9a227' : '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                      {file ? file.name : "Click to upload manuscript image"}
                    </p>
                  </div>
                  <input
                    type="file"
                    className="hidden"
                    accept="image/*"
                    onChange={(e) => setFile(e.target.files?.[0] || null)}
                  />
                </label>
              </div>

              {/* Prompt Section - Only show if LLM is not skip */}
              {llmModel !== "skip" && (
                <div className="mb-5">
                  <label className="flex items-center gap-2 mb-3 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                    <span>✍</span> Enter Thy Query
                  </label>

                  <textarea
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder="e.g., Translate this medieval Latin manuscript..."
                    className="w-full h-24 rounded-lg p-4 text-sm resize-none focus:outline-none"
                    style={{
                      background: 'rgba(26, 21, 16, 0.6)',
                      border: '1px solid rgba(201, 162, 39, 0.3)',
                      color: '#f5f0e6',
                      fontFamily: 'Cormorant Garamond, serif',
                      fontSize: '16px',
                    }}
                  />
                </div>
              )}

              {/* Run Button */}
              <button
                onClick={handleRunPipeline}
                disabled={loading || !file || (llmModel !== "skip" && !prompt)}
                className="w-full py-4 rounded-lg font-semibold transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                style={{
                  fontFamily: 'Cinzel, serif',
                  letterSpacing: '0.1em',
                  background: loading
                    ? 'rgba(61, 41, 20, 0.8)'
                    : 'linear-gradient(135deg, #722f37 0%, #8b3a42 50%, #722f37 100%)',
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
                    PROCESSING...
                  </span>
                ) : (
                  <span className="flex items-center justify-center gap-2">
                    TRANSCRIBE <span>→</span>
                  </span>
                )}
              </button>
            </div>
          </div>

          {/* Results Panel */}
          <div className="lg:col-span-2 space-y-4">
            <PipelineStage
              title="OCR Extraction"
              stepNumber={1}
              status={loading ? "running" : result ? "completed" : "idle"}
              output={result?.ocr_text}
            />
            <PipelineStage
              title="Text Correction"
              stepNumber={2}
              status={loading ? "running" : result ? "completed" : "idle"}
              output={correctionModel === "skip" && result ? "(Skipped)" : result?.corrected_text}
            />
            <PipelineStage
              title="RAG Retrieval"
              stepNumber={3}
              status={loading ? "running" : result ? "completed" : "idle"}
              output={result?.rag_context}
            />
            <PipelineStage
              title="LLM Translation"
              stepNumber={4}
              status={loading ? "running" : result ? "completed" : "idle"}
              output={result?.llm_response}
            />
          </div>
        </div>

        {/* Footer */}
        <footer className="mt-10 text-center text-sm italic" style={{ color: '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
          ✦ Built with FastAPI + Next.js • Anno Domini MMXXIV ✦
        </footer>
      </div>

      {/* API Key Settings Modal */}
      {user && token && (
        <ApiKeyModal
          isOpen={showSettings}
          onClose={() => setShowSettings(false)}
          savedKeys={user.api_keys}
          token={token}
          onKeysUpdated={fetchUser}
        />
      )}
    </div>
  );
}
