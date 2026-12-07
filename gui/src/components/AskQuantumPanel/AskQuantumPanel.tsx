import React, { useState } from 'react';
import { api, CircuitData } from '../../api/commands';
import { useCircuitStore } from '../../stores/circuitStore';

interface GeneratedDraft {
  label: string;
  summary: string;
  circuit: CircuitData;
  prompt: string;
}

const EXAMPLE_PROMPTS = [
  'Create a 2-qubit Bell entanglement circuit',
  'Create a 3-qubit GHZ state',
  'Create a W state on 5 qubits',
  'Quantum teleportation circuit',
  'Build a 3-qubit Quantum Fourier Transform',
];

export default function AskQuantumPanel() {
  const { loadFromTemplate } = useCircuitStore();

  // Strictly OFF by default, requires opt-in consent
  const [optInEnabled, setOptInEnabled] = useState<boolean>(false);
  const [mode, setMode] = useState<'template_matcher' | 'llm'>('template_matcher');
  const [apiKey, setApiKey] = useState<string>('');
  const [prompt, setPrompt] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<GeneratedDraft | null>(null);
  const [loadedToast, setLoadedToast] = useState<boolean>(false);

  const keyReady = mode === 'template_matcher' || apiKey.trim().length >= 8;
  const canGenerate = optInEnabled && keyReady && prompt.trim().length > 0 && !loading;

  const handleGenerate = async (customPrompt?: string) => {
    const q = (customPrompt ?? prompt).trim();
    if (!optInEnabled || !keyReady || !q) return;

    setError(null);
    setLoading(true);
    setLoadedToast(false);
    try {
      const res = await api.nl2qGenerate(q, optInEnabled, apiKey.trim(), mode);
      setDraft({
        label: res.label || 'Template-matched (not AI-generated) — verify',
        summary: res.summary,
        circuit: res.circuit,
        prompt: res.prompt,
      });
    } catch (e: any) {
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  const handleLoadForReview = () => {
    if (!draft) return;
    loadFromTemplate(draft.circuit);
    setLoadedToast(true);
  };

  return (
    <div className="flex flex-col h-full bg-[var(--bg-panel)] overflow-y-auto p-3 space-y-3 text-xs">
      {/* Header */}
      <div className="flex items-center justify-between pb-2 border-b border-[var(--border)]">
        <div className="flex items-center gap-2">
          <span className="text-[var(--accent-primary)] font-bold text-sm">Q</span>
          <span className="font-bold text-[var(--text-primary)]">Template Circuit Matcher &amp; LLM</span>
          <span className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-[9px] font-mono text-[var(--text-muted)]">
            {mode === 'template_matcher' ? 'Offline Pattern Matcher' : 'External LLM API'}
          </span>
        </div>
        <label className="flex items-center gap-1.5 cursor-pointer text-[11px]">
          <input
            type="checkbox"
            aria-label="Enable NL2Q Assistant"
            checked={optInEnabled}
            onChange={(e) => setOptInEnabled(e.target.checked)}
            className="accent-violet-500"
          />
          <span className={optInEnabled ? 'text-emerald-400 font-semibold' : 'text-[var(--text-muted)]'}>
            {optInEnabled ? 'Enabled' : 'Disabled (Default)'}
          </span>
        </label>
      </div>

      {/* Off-by-default & Mode / API Key Controls */}
      <div className="p-2.5 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-2">
        {!optInEnabled ? (
          <div className="text-[11px] text-[var(--text-muted)]">
            Prompt-to-circuit generation is <strong>off by default</strong>. Enable opt-in consent above to use the deterministic{' '}
            <strong>Template Matcher (no AI)</strong> offline or connect your own External LLM API key.
          </div>
        ) : (
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-[10px]">
              <span className="text-[var(--text-secondary)] font-semibold">Generator Mode:</span>
              <select
                aria-label="Generator Mode"
                value={mode}
                onChange={(e) => setMode(e.target.value as 'template_matcher' | 'llm')}
                className="px-2 py-1 rounded bg-[var(--bg-input)] border border-[var(--border)] text-[var(--text-primary)]"
              >
                <option value="template_matcher">Template Matcher (offline, no AI)</option>
                <option value="llm">External LLM API (OpenAI, requires real key)</option>
              </select>
            </div>
            {mode === 'llm' && (
              <div className="space-y-1">
                <label className="block text-[10px] font-semibold text-[var(--text-secondary)]">
                  User OpenAI API Key (Session Only — Sent Only to api.openai.com)
                </label>
                <input
                  type="password"
                  aria-label="NL2Q API Key"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-..."
                  className="w-full px-2.5 py-1.5 rounded bg-[var(--bg-input)] border border-[var(--border)] font-mono text-[11px] text-[var(--text-primary)]"
                />
              </div>
            )}
          </div>
        )}
      </div>

      {/* Prompt Input & Examples */}
      <div className="space-y-2">
        <div className="flex flex-wrap gap-1">
          {EXAMPLE_PROMPTS.map((eq) => (
            <button
              key={eq}
              disabled={!optInEnabled || !keyReady}
              onClick={() => {
                setPrompt(eq);
                handleGenerate(eq);
              }}
              className="px-2 py-1 rounded bg-[var(--bg-input)] border border-[var(--border)] text-[10px] text-[var(--text-secondary)] hover:border-violet-500/40 disabled:opacity-40"
            >
              {eq}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            aria-label="Natural language circuit prompt"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            disabled={!optInEnabled}
            placeholder={optInEnabled ? 'Describe a quantum circuit to draft...' : 'Enable NL2Q opt-in above to enter a prompt...'}
            className="flex-1 px-2.5 py-1.5 rounded-lg bg-[var(--bg-input)] border border-[var(--border)] text-[11px] text-[var(--text-primary)] disabled:opacity-50"
          />
          <button
            onClick={() => handleGenerate()}
            disabled={!canGenerate}
            className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold disabled:opacity-40"
          >
            {loading ? 'Drafting...' : 'Draft Circuit'}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-2.5 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-[11px]">
          {error}
        </div>
      )}

      {/* Review Card — NEVER executed automatically */}
      {draft && (
        <div className="p-3 rounded-xl border border-amber-500/40 bg-amber-500/5 space-y-2">
          <div className="flex items-center justify-between">
            <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40 font-mono text-[10px] font-bold">
              {draft.label}
            </span>
            <span className="text-[10px] text-[var(--text-muted)] font-mono">Review Only · Not Executed</span>
          </div>

          <div className="text-[11px] text-[var(--text-primary)]">{draft.summary}</div>

          <div className="p-2 rounded bg-[var(--bg-input)] border border-[var(--border)] font-mono text-[10px] space-y-0.5 max-h-40 overflow-y-auto">
            <div className="text-[var(--text-muted)]">
              Qubits: {draft.circuit.num_qubits} · Gates: {draft.circuit.gates.length}
            </div>
            {draft.circuit.gates.map((g, i) => (
              <div key={i} className="text-violet-300">
                {i + 1}. {g.name} q[{g.qubits.join(', ')}]
                {g.params && g.params.length > 0 ? ` (${g.params.join(', ')})` : ''}
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between pt-1">
            <button
              onClick={handleLoadForReview}
              className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-[11px]"
            >
              Insert into Composer for Review
            </button>
            {loadedToast && <span className="text-[10px] text-emerald-400 font-mono">Loaded into Composer ✓</span>}
          </div>
        </div>
      )}
    </div>
  );
}
