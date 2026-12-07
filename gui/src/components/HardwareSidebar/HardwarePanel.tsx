import React, { useEffect, useState, useCallback } from 'react';
import { useHardwareStore } from '../../stores/hardwareStore';
import { useCircuitStore } from '../../stores/circuitStore';
import { useJobStore } from '../../stores/jobStore';
import { api, ProviderInfo, JobCostEstimate } from '../../api/commands';

interface Props {
  serverReady?: boolean;
}

export default function HardwareSidebar({ serverReady = false }: Props) {
  const { backends, selectedBackend, setBackends, selectBackend, noiseConfig } = useHardwareStore();
  const { getCircuitData } = useCircuitStore();
  const { addJob, updateJob, setResults } = useJobStore();

  const [tab, setTab] = useState<'backends' | 'providers'>('backends');
  const [loading, setLoading] = useState(true);
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [storageBackend, setStorageBackend] = useState<string>('os_keychain');
  const [editingProvider, setEditingProvider] = useState<string | null>(null);
  const [secretInput, setSecretInput] = useState<string>('');
  const [testMessages, setTestMessages] = useState<Record<string, { ok: boolean; msg: string }>>({});
  const [ephemeralWarning, setEphemeralWarning] = useState<string | null>(null);

  // Cost & explicit confirmation state before submitting to real/paid hardware
  const [shotsInput, setShotsInput] = useState<number>(1024);
  const [pendingEstimate, setPendingEstimate] = useState<JobCostEstimate | null>(null);
  const [submitMessage, setSubmitMessage] = useState<string | null>(null);

  const refreshData = useCallback(async () => {
    try {
      const [hw, prov] = await Promise.all([
        api.listHardware(),
        api.listProviders().catch(() => ({ providers: [], storage_backend: 'os_keychain', ephemeral_warning: null })),
      ]);
      setBackends(hw);
      setProviders(prov.providers || []);
      setStorageBackend(prov.storage_backend || 'os_keychain');
      setEphemeralWarning(prov.ephemeral_warning || null);
      setLoading(false);
    } catch {
      setLoading(false);
    }
  }, [setBackends]);

  useEffect(() => {
    if (!serverReady) return;
    let cancelled = false;
    const load = async () => {
      for (let i = 0; i < 5; i++) {
        try {
          await refreshData();
          return;
        } catch {
          await new Promise((r) => setTimeout(r, 800));
        }
      }
      if (!cancelled) setLoading(false);
    };
    load();
    return () => {
      cancelled = true;
    };
  }, [serverReady, refreshData]);

  const handleSaveCredential = async (providerId: string) => {
    if (!secretInput.trim()) return;
    try {
      const res = await api.saveProviderCredential(providerId, secretInput.trim());
      setSecretInput('');
      setEditingProvider(null);
      if (res.ephemeral_warning) {
        setEphemeralWarning(res.ephemeral_warning);
      }
      setTestMessages((prev) => ({
        ...prev,
        [providerId]: {
          ok: true,
          msg:
            res.storage_backend === 'memory_ephemeral'
              ? `Stored in memory only (${res.masked_secret}) — will be lost on restart`
              : `Saved to ${res.storage_backend} (${res.masked_secret})`,
        },
      }));
      await refreshData();
    } catch (e: any) {
      setTestMessages((prev) => ({
        ...prev,
        [providerId]: { ok: false, msg: e?.message || 'Failed to save credential' },
      }));
    }
  };

  const handleDeleteCredential = async (providerId: string) => {
    await api.deleteProviderCredential(providerId);
    setTestMessages((prev) => ({
      ...prev,
      [providerId]: { ok: true, msg: 'Credential removed from keychain' },
    }));
    await refreshData();
  };

  const handleTestConnection = async (providerId: string) => {
    try {
      const res = await api.testProviderConnection(providerId);
      setTestMessages((prev) => ({
        ...prev,
        [providerId]: {
          ok: Boolean(res.connected && res.verified),
          msg: res.connected && res.verified
            ? `Verified connection (${res.latency_ms ?? 1} ms)`
            : res.message || `Not verified (${res.status})`,
        },
      }));
      await refreshData();
    } catch (e: any) {
      setTestMessages((prev) => ({
        ...prev,
        [providerId]: { ok: false, msg: e?.message || 'Connection not verified' },
      }));
    }
  };

  const handleRequestSubmit = async () => {
    setSubmitMessage(null);
    const circuit = getCircuitData();
    try {
      const est = await api.estimateJobCost(circuit, selectedBackend, shotsInput);
      if (est.requires_confirmation) {
        setPendingEstimate(est);
        return;
      }
      await executeConfirmed(false, false);
    } catch (e: any) {
      setSubmitMessage(e?.message || String(e));
    }
  };

  const executeConfirmed = async (confirmed: boolean, simulateLocally: boolean = false) => {
    setPendingEstimate(null);
    const circuit = getCircuitData();
    try {
      const job = await api.executeCircuit(
        circuit,
        selectedBackend,
        shotsInput,
        noiseConfig,
        'statevector',
        undefined,
        confirmed,
        simulateLocally
      );
      addJob(job);
      const modeTag = job.execution_mode === 'local_simulation' ? ' [LOCAL SIMULATION ONLY]' : '';
      setSubmitMessage(`Submitted ${job.job_id.slice(0, 8)} to ${job.backend}${modeTag}`);
      setTimeout(async () => {
        try {
          const status = await api.getJobStatus(job.job_id);
          updateJob(status);
          if (status.status === 'completed') {
            const res = await api.getResults(job.job_id);
            setResults(job.job_id, res);
          }
        } catch {}
      }, 200);
    } catch (e: any) {
      setSubmitMessage(e?.message || String(e));
    }
  };

  const providerGroups = [...new Set(backends.map((b) => b.provider))];

  if (!serverReady) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-[var(--text-muted)] p-4">
        <span className="text-2xl mb-2 opacity-30">⚡</span>
        <span className="text-[11px] font-medium text-[var(--text-secondary)] mb-1">Server not connected</span>
        <span className="text-[10px] text-center opacity-60">Starting Python backend. Backends will appear once connected.</span>
      </div>
    );
  }

  if (loading && serverReady) {
    return (
      <div className="flex items-center justify-center h-full text-[var(--text-muted)]">
        <span className="w-3 h-3 border-2 border-[var(--accent-primary)] border-t-transparent rounded-full animate-spin mr-2" />
        <span className="text-[10px]">Loading backends...</span>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Sub-navigation: Backends vs Provider Credentials */}
      <div className="flex items-center border-b border-[var(--border)] bg-[var(--bg-card)] text-[10px]">
        <button
          onClick={() => setTab('backends')}
          className={`flex-1 py-1.5 font-semibold transition-colors ${
            tab === 'backends' ? 'text-[var(--accent-primary)] border-b-2 border-[var(--accent-primary)]' : 'text-[var(--text-muted)]'
          }`}
        >
          Backends ({backends.length})
        </button>
        <button
          onClick={() => setTab('providers')}
          className={`flex-1 py-1.5 font-semibold transition-colors ${
            tab === 'providers' ? 'text-[var(--accent-primary)] border-b-2 border-[var(--accent-primary)]' : 'text-[var(--text-muted)]'
          }`}
        >
          Providers ({providers.length})
        </button>
      </div>

      {tab === 'providers' ? (
        <div className="flex-1 overflow-auto p-2 space-y-2 text-[10px]">
          <div className="p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--border)] text-[9px] text-[var(--text-muted)] space-y-1">
            <div>
              Keyring Backend:{' '}
              <span className={`font-mono ${storageBackend === 'memory_ephemeral' ? 'text-amber-400' : 'text-emerald-400'}`}>
                {storageBackend}
              </span>{' '}
              (no plaintext files)
            </div>
            {(ephemeralWarning || storageBackend === 'memory_ephemeral') && (
              <div role="alert" className="text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded px-1.5 py-1">
                {ephemeralWarning ||
                  'Memory-only storage: no unlocked OS keychain detected. Credentials will be lost on restart.'}
              </div>
            )}
          </div>

          {providers.map((p) => {
            const tm = testMessages[p.provider];
            const isEditing = editingProvider === p.provider;
            return (
              <div key={p.provider} className="p-2 rounded-lg border border-[var(--border)] bg-[var(--bg-card)] space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-[var(--text-primary)]">{p.provider}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded font-mono text-[9px] ${
                      p.status === 'connected'
                        ? 'bg-emerald-500/20 text-emerald-400'
                        : p.has_credentials
                        ? 'bg-sky-500/20 text-sky-400'
                        : 'bg-[var(--bg-input)] text-[var(--text-muted)]'
                    }`}
                  >
                    {p.has_credentials ? p.masked_secret || 'stored' : 'no token'}
                  </span>
                </div>

                <div className="flex items-center justify-between text-[9px] text-[var(--text-muted)] font-mono">
                  <span>Queue: {p.queue_length}</span>
                  <span>{p.verified_on_hardware ? 'verified on hardware' : 'untested on hardware'}</span>
                </div>

                {isEditing ? (
                  <div className="space-y-1 pt-1">
                    <input
                      type="password"
                      aria-label={`${p.provider} API Token`}
                      value={secretInput}
                      onChange={(e) => setSecretInput(e.target.value)}
                      placeholder="Paste API key / token..."
                      className="w-full px-2 py-1 rounded bg-[var(--bg-input)] border border-[var(--border)] text-[var(--text-primary)] font-mono text-[10px]"
                    />
                    <div className="flex gap-1">
                      <button
                        onClick={() => handleSaveCredential(p.provider)}
                        className="flex-1 py-1 rounded bg-violet-600 text-white font-semibold"
                      >
                        Save to Keychain
                      </button>
                      <button
                        onClick={() => {
                          setEditingProvider(null);
                          setSecretInput('');
                        }}
                        className="px-2 py-1 rounded bg-[var(--bg-input)] text-[var(--text-muted)]"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center gap-1 pt-0.5">
                    <button
                      onClick={() => {
                        setEditingProvider(p.provider);
                        setSecretInput('');
                      }}
                      className="px-2 py-0.5 rounded bg-[var(--bg-input)] hover:bg-[var(--bg-hover)] text-[var(--text-secondary)]"
                    >
                      {p.has_credentials ? 'Update Key' : 'Add Key'}
                    </button>
                    <button
                      onClick={() => handleTestConnection(p.provider)}
                      className="px-2 py-0.5 rounded bg-violet-600/20 text-violet-300 border border-violet-500/30"
                    >
                      Test Connection
                    </button>
                    {p.has_credentials && (
                      <button
                        onClick={() => handleDeleteCredential(p.provider)}
                        className="ml-auto px-1.5 py-0.5 rounded text-red-400 hover:bg-red-500/10"
                      >
                        Remove
                      </button>
                    )}
                  </div>
                )}

                {tm && (
                  <div className={`text-[9px] font-mono ${tm.ok ? 'text-emerald-400' : 'text-amber-400'}`}>
                    {tm.msg}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <>
          <div className="p-2 space-y-2 overflow-auto flex-1">
            {providerGroups.map((provider) => (
              <div key={provider} className="animate-fade-in">
                <div className="text-[9px] text-[var(--text-muted)] uppercase tracking-widest px-1 mb-1 font-semibold">
                  {provider}
                </div>
                {backends
                  .filter((b) => b.provider === provider)
                  .map((b) => {
                    const backendId = b.id || b.name;
                    const isSelected = selectedBackend === backendId || selectedBackend === b.name;
                    return (
                      <button
                        key={backendId}
                        onClick={() => selectBackend(backendId)}
                        className={`w-full text-left p-2 rounded-lg text-xs transition-all duration-150 mb-0.5 ${
                          isSelected
                            ? 'bg-[var(--accent-primary)]/10 border border-[var(--accent-primary)]/20 shadow-sm shadow-[var(--accent-primary)]/5'
                            : 'panel-hover border border-transparent'
                        }`}
                      >
                        <div className="flex items-center gap-2">
                          <span
                            className={`w-1.5 h-1.5 rounded-full ${
                              b.status === 'online'
                                ? 'bg-[var(--accent-success)]'
                                : b.status === 'offline'
                                ? 'bg-[var(--accent-error)]'
                                : 'bg-[var(--accent-warning)]'
                            }`}
                          />
                          <span className="font-medium text-[var(--text-primary)] truncate">{b.name}</span>
                          {b.queue_length !== undefined && (
                            <span className="ml-auto text-[9px] font-mono text-[var(--text-muted)]">
                              Q:{b.queue_length}
                            </span>
                          )}
                        </div>
                        <div className="mt-1 ml-3.5 flex flex-wrap items-center gap-1.5 text-[9px] text-[var(--text-muted)]">
                          <span>{b.num_qubits}q</span>
                          <span>·</span>
                          <span
                            className={
                              b.backend_type === 'real'
                                ? 'text-[var(--accent-warning)]'
                                : b.backend_type === 'hybrid'
                                ? 'text-cyan-400'
                                : ''
                            }
                          >
                            {b.verification_label || (b.backend_type === 'real' ? 'untested on hardware' : b.backend_type)}
                          </span>
                        </div>
                      </button>
                    );
                  })}
              </div>
            ))}
            {backends.length === 0 && !loading && (
              <div className="text-center py-8 text-[var(--text-muted)]">
                <span className="text-2xl block mb-2 opacity-30">⚡</span>
                <span className="text-[10px]">No backends available</span>
              </div>
            )}
          </div>

          {/* Active Backend & Submit Confirmation Bar */}
          {selectedBackend && (
            <div className="p-2 border-t border-[var(--border)] bg-[var(--bg-panel)] space-y-2">
              <div className="flex items-center justify-between text-[10px]">
                <span className="font-semibold text-[var(--text-primary)] truncate">Active: {selectedBackend}</span>
                <input
                  type="number"
                  aria-label="Hardware Shots"
                  value={shotsInput}
                  min={1}
                  max={100000}
                  onChange={(e) => setShotsInput(Math.max(1, Number(e.target.value) || 1))}
                  className="w-16 px-1.5 py-0.5 rounded bg-[var(--bg-input)] border border-[var(--border)] font-mono text-[10px]"
                />
              </div>

              {pendingEstimate ? (
                <div className="p-2 rounded-lg bg-amber-500/10 border border-amber-500/40 space-y-1.5 text-[10px]">
                  <div className="font-bold text-amber-300">Confirm Local Simulation Dry-Run</div>
                  <div className="font-mono text-[9px] text-[var(--text-secondary)]">
                    Target Profile: {pendingEstimate.backend} ({pendingEstimate.backend_type}) · Queue: {pendingEstimate.queue_length}
                    <br />
                    Shots: {pendingEstimate.shots} · Est. QPU Cost: {pendingEstimate.total_cost.toFixed(4)} credits
                    <br />
                    <span className="text-amber-300 font-semibold">
                      Live QPU submission is not available in this build; runs on local simulator only.
                    </span>
                  </div>
                  <div className="flex gap-1">
                    <button
                      onClick={() => executeConfirmed(true, true)}
                      className="flex-1 py-1 rounded bg-amber-500 text-black font-bold"
                    >
                      Run Local Simulation
                    </button>
                    <button
                      onClick={() => setPendingEstimate(null)}
                      className="px-2 py-1 rounded bg-[var(--bg-input)] text-[var(--text-muted)]"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  onClick={handleRequestSubmit}
                  className="w-full py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold text-[11px]"
                >
                  Estimate &amp; Submit Job
                </button>
              )}

              {submitMessage && <div className="text-[9px] font-mono text-sky-400 break-words">{submitMessage}</div>}
            </div>
          )}
        </>
      )}
    </div>
  );
}
