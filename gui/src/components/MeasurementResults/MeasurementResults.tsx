import React, { useState } from 'react';
import {
  useJobStore,
  SavedRunSnapshot,
  formatRunAsCSV,
  formatRunAsJSON,
  formatRunAsNotebook,
} from '../../stores/jobStore';
import { useCircuitStore } from '../../stores/circuitStore';
import { useHardwareStore } from '../../stores/hardwareStore';

interface Props {
  compact?: boolean;
}

function downloadFile(content: string, filename: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function MeasurementResults({ compact = false }: Props) {
  const {
    activeJobId,
    jobs,
    results,
    savedRuns,
    saveRunSnapshot,
    deleteSavedRun,
    compareRunIds,
    setCompareRunIds,
    setActiveJob,
    setResults,
  } = useJobStore();
  const { getCircuitData } = useCircuitStore();
  const { selectedBackend, noiseConfig } = useHardwareStore();

  const [viewTab, setViewTab] = useState<'distribution' | 'history' | 'compare'>('distribution');
  const data = activeJobId ? results[activeJobId] : null;
  const activeJob = activeJobId ? jobs.find((j) => j.job_id === activeJobId) : null;

  const handleSaveCurrent = () => {
    if (!data?.counts) return;
    const circuit = getCircuitData();
    saveRunSnapshot({
      label: `Run ${savedRuns.length + 1} (${data.backend || selectedBackend})`,
      backend: data.backend || activeJob?.backend || selectedBackend,
      simulator: data.simulator || activeJob?.simulator || 'statevector',
      shots: data.shots || activeJob?.shots || Object.values(data.counts as Record<string, number>).reduce((a, b) => a + b, 0),
      seed: data.seed ?? activeJob?.seed,
      versions: { sdk: '1.3.0', gui: '1.3.0' },
      circuit,
      noise: noiseConfig.enabled ? noiseConfig : undefined,
      counts: data.counts,
      probabilities: data.probabilities,
    });
  };

  const buildActiveSnapshot = (): SavedRunSnapshot | null => {
    if (!data?.counts) return null;
    const total = Object.values(data.counts as Record<string, number>).reduce((a, b) => a + b, 0);
    return {
      id: activeJobId || 'current',
      label: `Current Run`,
      timestamp: new Date().toISOString(),
      backend: data.backend || activeJob?.backend || selectedBackend,
      simulator: data.simulator || activeJob?.simulator || 'statevector',
      shots: data.shots || activeJob?.shots || total,
      seed: data.seed ?? activeJob?.seed,
      versions: { sdk: '1.3.0', gui: '1.3.0' },
      circuit: getCircuitData(),
      noise: noiseConfig.enabled ? noiseConfig : undefined,
      counts: data.counts,
      probabilities: data.probabilities,
    };
  };

  // Top tab navigation when not compact
  const renderTabs = () =>
    !compact && (
      <div className="flex items-center justify-between px-3 py-1.5 border-b border-[var(--border)] bg-[var(--bg-card)] text-[10px]">
        <div className="flex items-center gap-1">
          <button
            onClick={() => setViewTab('distribution')}
            className={`px-2 py-0.5 rounded font-medium ${
              viewTab === 'distribution' ? 'bg-violet-600 text-white' : 'text-[var(--text-muted)] hover:bg-[var(--bg-input)]'
            }`}
          >
            Distribution
          </button>
          <button
            onClick={() => setViewTab('history')}
            className={`px-2 py-0.5 rounded font-medium ${
              viewTab === 'history' ? 'bg-violet-600 text-white' : 'text-[var(--text-muted)] hover:bg-[var(--bg-input)]'
            }`}
          >
            History ({savedRuns.length})
          </button>
          <button
            onClick={() => setViewTab('compare')}
            className={`px-2 py-0.5 rounded font-medium ${
              viewTab === 'compare' ? 'bg-violet-600 text-white' : 'text-[var(--text-muted)] hover:bg-[var(--bg-input)]'
            }`}
          >
            Compare
          </button>
        </div>

        {data?.counts && (
          <div className="flex items-center gap-1">
            <button
              onClick={handleSaveCurrent}
              title="Save snapshot to local history"
              className="px-1.5 py-0.5 rounded bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-600/30"
            >
              Save Run
            </button>
            <button
              onClick={() => {
                const snap = buildActiveSnapshot();
                if (snap) downloadFile(formatRunAsCSV(snap), `abirqu-${snap.id}.csv`, 'text/csv');
              }}
              className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
            >
              CSV
            </button>
            <button
              onClick={() => {
                const snap = buildActiveSnapshot();
                if (snap) downloadFile(formatRunAsJSON(snap), `abirqu-${snap.id}.json`, 'application/json');
              }}
              className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
            >
              JSON
            </button>
            <button
              onClick={() => {
                const snap = buildActiveSnapshot();
                if (snap) downloadFile(formatRunAsNotebook(snap), `abirqu-${snap.id}.ipynb`, 'application/x-ipynb+json');
              }}
              className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
            >
              .ipynb
            </button>
          </div>
        )}
      </div>
    );

  if (viewTab === 'history' && !compact) {
    return (
      <div className="flex flex-col h-full overflow-hidden">
        {renderTabs()}
        <div className="flex-1 overflow-auto p-3 space-y-2">
          {savedRuns.length === 0 ? (
            <div className="text-center text-[11px] text-[var(--text-muted)] py-8">
              No saved runs yet. Execute a circuit or click &quot;Save Run&quot;.
            </div>
          ) : (
            savedRuns.map((run) => {
              const isA = compareRunIds[0] === run.id;
              const isB = compareRunIds[1] === run.id;
              return (
                <div
                  key={run.id}
                  className="p-2.5 rounded-lg border border-[var(--border)] bg-[var(--bg-card)] space-y-1.5 text-[10px]"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-[var(--text-primary)]">{run.label}</span>
                    <span className="font-mono text-[var(--text-muted)]">
                      {new Date(run.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="font-mono text-[9px] text-[var(--text-muted)] flex flex-wrap gap-2">
                    <span>Backend: {run.backend}</span>
                    <span>Sim: {run.simulator}</span>
                    <span>Shots: {run.shots}</span>
                    <span>Seed: {run.seed ?? 'none'}</span>
                    <span>SDK: v{run.versions.sdk}</span>
                    <span>Q: {run.circuit.num_qubits}</span>
                  </div>
                  <div className="flex items-center gap-1.5 pt-1">
                    <button
                      onClick={() => setCompareRunIds([run.id, compareRunIds[1]])}
                      className={`px-1.5 py-0.5 rounded font-mono ${
                        isA ? 'bg-violet-600 text-white' : 'bg-[var(--bg-input)] text-[var(--text-secondary)]'
                      }`}
                    >
                      Set A
                    </button>
                    <button
                      onClick={() => setCompareRunIds([compareRunIds[0], run.id])}
                      className={`px-1.5 py-0.5 rounded font-mono ${
                        isB ? 'bg-sky-600 text-white' : 'bg-[var(--bg-input)] text-[var(--text-secondary)]'
                      }`}
                    >
                      Set B
                    </button>
                    <button
                      onClick={() => {
                        setActiveJob(run.id);
                        setResults(run.id, {
                          counts: run.counts,
                          probabilities: run.probabilities,
                          shots: run.shots,
                          backend: run.backend,
                          simulator: run.simulator,
                          seed: run.seed,
                        });
                        setViewTab('distribution');
                      }}
                      className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-emerald-400"
                    >
                      Load
                    </button>
                    <button
                      onClick={() => downloadFile(formatRunAsCSV(run), `abirqu-${run.id}.csv`, 'text/csv')}
                      className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-[var(--text-muted)]"
                    >
                      CSV
                    </button>
                    <button
                      onClick={() => downloadFile(formatRunAsNotebook(run), `abirqu-${run.id}.ipynb`, 'application/x-ipynb+json')}
                      className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] text-[var(--text-muted)]"
                    >
                      .ipynb
                    </button>
                    <button
                      onClick={() => deleteSavedRun(run.id)}
                      className="ml-auto px-1.5 py-0.5 rounded text-red-400 hover:bg-red-500/10"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    );
  }

  if (viewTab === 'compare' && !compact) {
    const runA = savedRuns.find((r) => r.id === compareRunIds[0]) || savedRuns[0] || null;
    const runB = savedRuns.find((r) => r.id === compareRunIds[1]) || savedRuns[1] || null;

    const totalA = runA ? Object.values(runA.counts).reduce((a, b) => a + b, 0) || 1 : 1;
    const totalB = runB ? Object.values(runB.counts).reduce((a, b) => a + b, 0) || 1 : 1;
    const allStates = Array.from(
      new Set([...Object.keys(runA?.counts || {}), ...Object.keys(runB?.counts || {})])
    ).sort();
    const tvd =
      runA && runB
        ? 0.5 *
          allStates.reduce(
            (sum, s) => sum + Math.abs((runA.counts[s] || 0) / totalA - (runB.counts[s] || 0) / totalB),
            0
          )
        : 0;

    return (
      <div className="flex flex-col h-full overflow-hidden">
        {renderTabs()}
        <div className="flex-1 overflow-auto p-3 space-y-3 text-[10px]">
          {!runA || !runB ? (
            <div className="text-center text-[var(--text-muted)] py-8">
              Save at least 2 runs and mark Run A &amp; Run B in History to compare side by side.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2 rounded border border-violet-500/30 bg-violet-500/10">
                  <div className="font-bold text-violet-300">A: {runA.label}</div>
                  <div className="font-mono text-[9px] text-[var(--text-muted)]">
                    {runA.simulator} · {runA.shots} shots · seed={runA.seed ?? 'none'}
                  </div>
                </div>
                <div className="p-2 rounded border border-sky-500/30 bg-sky-500/10">
                  <div className="font-bold text-sky-300">B: {runB.label}</div>
                  <div className="font-mono text-[9px] text-[var(--text-muted)]">
                    {runB.simulator} · {runB.shots} shots · seed={runB.seed ?? 'none'}
                  </div>
                </div>
              </div>

              <div className="p-2 rounded bg-[var(--bg-input)] border border-[var(--border)] flex justify-between font-mono">
                <span>Distribution Divergence (TVD)</span>
                <span className="font-bold text-amber-400">TVD = {tvd.toFixed(4)}</span>
              </div>

              <div className="space-y-2">
                {allStates.map((s) => {
                  const pA = (runA.counts[s] || 0) / totalA;
                  const pB = (runB.counts[s] || 0) / totalB;
                  const diff = pB - pA;
                  return (
                    <div key={s} className="space-y-0.5 font-mono">
                      <div className="flex justify-between">
                        <span className="font-bold text-[var(--text-primary)]">|{s}⟩</span>
                        <span className="text-[var(--text-muted)]">
                          A: {(pA * 100).toFixed(1)}% | B: {(pB * 100).toFixed(1)}% (Δ {diff >= 0 ? '+' : ''}
                          {(diff * 100).toFixed(1)}%)
                        </span>
                      </div>
                      <div className="h-1.5 bg-[var(--bg-input)] rounded overflow-hidden">
                        <div className="h-full bg-violet-500" style={{ width: `${pA * 100}%` }} />
                      </div>
                      <div className="h-1.5 bg-[var(--bg-input)] rounded overflow-hidden">
                        <div className="h-full bg-sky-400" style={{ width: `${pB * 100}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </div>
    );
  }

  if (!data?.counts) {
    return (
      <div className="flex flex-col h-full">
        {renderTabs()}
        <div className="flex flex-col items-center justify-center flex-1 text-[var(--text-muted)]">
          <span className="text-3xl mb-2 opacity-20">📊</span>
          <span className="text-[11px]">No measurement data yet</span>
        </div>
      </div>
    );
  }

  const counts = data.counts as Record<string, number>;
  const exactProbs = (data.probabilities || {}) as Record<string, number>;
  const hasExact = Object.keys(exactProbs).length > 0;
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const entries = Object.entries(counts)
    .map(([state, count]) => ({
      state,
      count,
      prob: total > 0 ? count / total : 0,
      exact: exactProbs[state],
    }))
    .sort((a, b) => b.count - a.count);
  const maxCount = entries.length > 0 ? Math.max(...entries.map((e) => e.count)) : 0;
  const numQubits = entries[0]?.state.length || 0;

  // Per-qubit bias
  const qubitStats = [];
  for (let q = 0; q < numQubits; q++) {
    let p0 = 0;
    for (const { state, count } of entries) {
      if (state[q] === '0') p0 += count;
    }
    qubitStats.push({ qubit: q, p0: total > 0 ? p0 / total : 0, p1: total > 0 ? 1 - p0 / total : 0 });
  }

  // Entropy
  const entropy = -entries.reduce((sum, e) => {
    const p = e.prob;
    return sum + (p > 1e-10 ? p * Math.log2(p) : 0);
  }, 0);

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {renderTabs()}
      <div className="flex-1 overflow-auto p-3 space-y-4">
        {/* Histogram */}
        <div>
          <div className="flex items-center justify-between mb-2 gap-2">
            <div className="flex items-center gap-2">
              <span className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider font-medium">
                Distribution {hasExact ? '(Sampled vs Exact)' : ''}
              </span>
              <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400 border border-amber-500/30 font-semibold uppercase">
                Simulation ({data.backend || activeJob?.backend || 'local'})
              </span>
            </div>
            <span className="text-[10px] text-[var(--text-muted)]">{total} shots</span>
          </div>
          <div className="space-y-1.5">
            {entries.map(({ state, count, prob, exact }, i) => (
              <div key={state} className="space-y-0.5 animate-fade-in" style={{ animationDelay: `${i * 20}ms` }}>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-mono text-[var(--accent-primary)] w-12 text-right">{state}</span>
                  <div className="flex-1 h-5 bg-[var(--bg-input)] rounded-md overflow-hidden relative">
                    <div
                      className="h-full rounded-md transition-all duration-500"
                      style={{
                        width: `${maxCount > 0 ? (count / maxCount) * 100 : 0}%`,
                        background: `linear-gradient(90deg, #8b5cf6, #c084fc)`,
                      }}
                    />
                    <span className="absolute inset-0 flex items-center justify-center text-[9px] font-mono text-white/80 mix-blend-difference font-medium">
                      {count}
                    </span>
                  </div>
                  <span className="text-[9px] text-[var(--text-muted)] w-16 text-right font-mono">
                    {(prob * 100).toFixed(1)}%
                    {exact !== undefined ? ` (${(exact * 100).toFixed(0)}%)` : ''}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Per-qubit bias */}
        {!compact && qubitStats.length > 0 && (
          <div>
            <div className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider font-medium mb-2">Per-Qubit Bias</div>
            <div className="flex gap-2">
              {qubitStats.map(({ qubit, p0, p1 }) => (
                <div key={qubit} className="flex-1 text-center">
                  <div className="text-[9px] text-[var(--text-muted)] mb-1">q{qubit}</div>
                  <div className="h-16 bg-[var(--bg-input)] rounded-lg relative overflow-hidden">
                    <div
                      className="absolute bottom-0 left-0 right-0 rounded-b-lg transition-all duration-500"
                      style={{
                        height: `${p1 * 100}%`,
                        background: 'linear-gradient(to top, #8b5cf6, #a78bfa)',
                      }}
                    />
                    <div className="absolute inset-0 flex flex-col items-center justify-center text-[9px] font-mono">
                      <span className="text-[var(--accent-success)] font-medium">{(p0 * 100).toFixed(0)}%</span>
                      <span className="text-[var(--accent-error)] font-medium">{(p1 * 100).toFixed(0)}%</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Stats */}
        {!compact && (
          <div className="grid grid-cols-2 gap-2">
            <StatCard label="Shots" value={String(total)} />
            <StatCard label="States" value={String(entries.length)} />
            <StatCard label="Entropy" value={`${entropy.toFixed(2)} bits`} />
            <StatCard label="Most likely" value={entries[0]?.state || '-'} highlight />
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className="p-2 rounded-lg bg-[var(--bg-input)] border border-[var(--border)]">
      <div className="text-[9px] text-[var(--text-muted)] uppercase tracking-wider">{label}</div>
      <div className={`text-xs font-medium mt-0.5 ${highlight ? 'text-[var(--accent-primary)]' : 'text-[var(--text-primary)]'}`}>
        {value}
      </div>
    </div>
  );
}
