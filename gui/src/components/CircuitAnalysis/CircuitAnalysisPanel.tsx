import React, { useState, useEffect, useCallback } from 'react';
import { useCircuitStore } from '../../stores/circuitStore';
import { api, CircuitAnalysisMetrics } from '../../api/commands';

export interface CircuitAnalysisResponse {
  target: string;
  optimization_level: number;
  native_gates: string[];
  coupling_map: {
    target: string;
    topology: string;
    num_qubits: number;
    edges: [number, number][];
  };
  before: CircuitAnalysisMetrics;
  after: CircuitAnalysisMetrics;
  diff: {
    depth_delta: number;
    total_gates_delta: number;
    two_qubit_delta: number;
    time_ns_delta: number;
    gate_count_diff: Record<string, number>;
  };
  success: boolean;
}

const TARGET_OPTIONS = [
  { id: 'ibm', label: 'IBM (Heavy-Hex)' },
  { id: 'google', label: 'Google (2D Grid)' },
  { id: 'rigetti', label: 'Rigetti (Linear)' },
  { id: 'ionq', label: 'IonQ (All-to-All)' },
  { id: 'quantinuum', label: 'Quantinuum (All-to-All)' },
  { id: 'oqc', label: 'OQC (Grid)' },
  { id: 'spinq', label: 'SpinQ (Linear)' },
  { id: 'neutral_atom', label: 'Neutral Atom (Grid)' },
  { id: 'generic', label: 'Generic' },
];

export default function CircuitAnalysisPanel() {
  const { getCircuitData, numQubits, gates } = useCircuitStore();
  const [target, setTarget] = useState<string>('ibm');
  const [optLevel, setOptLevel] = useState<number>(1);
  const [analysis, setAnalysis] = useState<CircuitAnalysisResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const runAnalysis = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const circuit = getCircuitData();
      const res = await api.analyzeCircuit(circuit, target, optLevel);
      setAnalysis(res);
    } catch (e: any) {
      setError(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  }, [getCircuitData, target, optLevel]);

  useEffect(() => {
    runAnalysis();
  }, [target, optLevel, numQubits, gates.length, runAnalysis]);

  const formatDelta = (val: number, unit = '') => {
    const sign = val > 0 ? '+' : '';
    return `${sign}${val}${unit}`;
  };

  return (
    <div className="flex flex-col h-full bg-[var(--bg-primary)] overflow-y-auto p-4 space-y-4 text-xs">
      {/* Header & Target Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)]">
        <div>
          <h2 className="text-sm font-bold text-[var(--text-primary)]">Circuit Analysis & Transpile Preview</h2>
          <p className="text-[11px] text-[var(--text-muted)]">
            Depth, gate counts, critical path, target coupling map & before/after diff
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Target Backend"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg bg-[var(--bg-input)] border border-[var(--border)] text-[var(--text-primary)] text-xs"
          >
            {TARGET_OPTIONS.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </select>
          <select
            aria-label="Optimization Level"
            value={optLevel}
            onChange={(e) => setOptLevel(Number(e.target.value))}
            className="px-2.5 py-1.5 rounded-lg bg-[var(--bg-input)] border border-[var(--border)] text-[var(--text-primary)] text-xs"
          >
            <option value={0}>Opt Level 0</option>
            <option value={1}>Opt Level 1</option>
            <option value={2}>Opt Level 2</option>
            <option value={3}>Opt Level 3</option>
          </select>
          <button
            onClick={runAnalysis}
            disabled={loading}
            className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold transition-all disabled:opacity-50"
          >
            {loading ? 'Analyzing...' : 'Refresh Analysis'}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-xs">
          {error}
        </div>
      )}

      {analysis && (
        <>
          {/* Metric Summary Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard
              label="Circuit Depth"
              beforeVal={analysis.before.depth}
              afterVal={analysis.after.depth}
              delta={formatDelta(analysis.diff.depth_delta)}
            />
            <MetricCard
              label="Total Gates"
              beforeVal={analysis.before.total_gates}
              afterVal={analysis.after.total_gates}
              delta={formatDelta(analysis.diff.total_gates_delta)}
            />
            <MetricCard
              label="Two-Qubit Gates"
              beforeVal={analysis.before.two_qubit_gates}
              afterVal={analysis.after.two_qubit_gates}
              delta={formatDelta(analysis.diff.two_qubit_delta)}
            />
            <MetricCard
              label="Est. Schedule Time"
              beforeVal={`${analysis.before.estimated_time_ns.toFixed(0)} ns`}
              afterVal={`${analysis.after.estimated_time_ns.toFixed(0)} ns`}
              delta={formatDelta(Math.round(analysis.diff.time_ns_delta), ' ns')}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Critical Path */}
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-[var(--text-primary)]">Critical Path</h3>
                <span className="text-[10px] font-mono text-[var(--text-muted)]">
                  Length: {analysis.before.critical_path.length} layers
                </span>
              </div>
              {analysis.before.critical_path.length === 0 ? (
                <div className="text-[var(--text-muted)] py-4 text-center">Empty circuit</div>
              ) : (
                <div className="flex flex-wrap items-center gap-1.5">
                  {analysis.before.critical_path.map((step, i) => (
                    <React.Fragment key={step.index}>
                      <div className="px-2 py-1 rounded bg-violet-500/15 border border-violet-500/30 font-mono text-[10px] text-violet-300">
                        L{step.layer}: {step.name}({step.qubits.join(',')})
                      </div>
                      {i < analysis.before.critical_path.length - 1 && (
                        <span className="text-[var(--text-muted)]">→</span>
                      )}
                    </React.Fragment>
                  ))}
                </div>
              )}

              <div className="pt-2 border-t border-[var(--border)]">
                <div className="text-[10px] text-[var(--text-muted)] uppercase tracking-wider mb-1">
                  Target Native Basis ({analysis.target.toUpperCase()})
                </div>
                <div className="flex flex-wrap gap-1">
                  {analysis.native_gates.map((g) => (
                    <span
                      key={g}
                      className="px-1.5 py-0.5 rounded bg-[var(--bg-input)] font-mono text-[10px] text-emerald-400 border border-emerald-500/20"
                    >
                      {g}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            {/* Coupling Map SVG Visualization */}
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-2">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-[var(--text-primary)]">Coupling Map Topology</h3>
                <span className="text-[10px] font-mono text-sky-400">
                  {analysis.coupling_map.topology} ({analysis.coupling_map.edges.length} edges)
                </span>
              </div>
              <CouplingMapSVG
                numQubits={analysis.coupling_map.num_qubits}
                edges={analysis.coupling_map.edges}
              />
            </div>
          </div>

          {/* Before / After Transpilation Diff */}
          <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-3">
            <h3 className="font-semibold text-[var(--text-primary)]">Transpilation Diff (Before vs After)</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 font-mono text-[11px]">
              <div className="p-2.5 rounded-lg bg-[var(--bg-input)] border border-[var(--border)] space-y-1">
                <div className="text-[10px] uppercase tracking-wider text-amber-400 font-semibold">
                  Original ({analysis.before.total_gates} gates, depth {analysis.before.depth})
                </div>
                <div className="max-h-36 overflow-y-auto space-y-0.5">
                  {analysis.before.gates.length === 0 ? (
                    <span className="text-[var(--text-muted)]">No gates</span>
                  ) : (
                    analysis.before.gates.map((g, idx) => (
                      <div key={idx} className="text-red-300/90">
                        - {g.name} q[{g.qubits.join(', ')}]
                        {g.params && g.params.length > 0 ? ` (${g.params.map((p) => p.toFixed(3)).join(', ')})` : ''}
                      </div>
                    ))
                  )}
                </div>
              </div>

              <div className="p-2.5 rounded-lg bg-[var(--bg-input)] border border-[var(--border)] space-y-1">
                <div className="text-[10px] uppercase tracking-wider text-emerald-400 font-semibold">
                  Transpiled ({analysis.after.total_gates} gates, depth {analysis.after.depth})
                </div>
                <div className="max-h-36 overflow-y-auto space-y-0.5">
                  {analysis.after.gates.length === 0 ? (
                    <span className="text-[var(--text-muted)]">No gates</span>
                  ) : (
                    analysis.after.gates.map((g, idx) => (
                      <div key={idx} className="text-emerald-300/90">
                        + {g.name} q[{g.qubits.join(', ')}]
                        {g.params && g.params.length > 0 ? ` (${g.params.map((p) => p.toFixed(3)).join(', ')})` : ''}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>

            {/* Gate Count Delta Pills */}
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(analysis.diff.gate_count_diff).map(([name, delta]) => (
                <span
                  key={name}
                  className={`px-2 py-0.5 rounded font-mono text-[10px] border ${
                    delta > 0
                      ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                      : delta < 0
                      ? 'bg-red-500/10 border-red-500/30 text-red-400'
                      : 'bg-[var(--bg-input)] border-[var(--border)] text-[var(--text-muted)]'
                  }`}
                >
                  {name}: {analysis.before.gate_counts[name] || 0} → {analysis.after.gate_counts[name] || 0} ({formatDelta(delta)})
                </span>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function MetricCard({
  label,
  beforeVal,
  afterVal,
  delta,
}: {
  label: string;
  beforeVal: number | string;
  afterVal: number | string;
  delta: string;
}) {
  return (
    <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-1">
      <div className="text-[10px] uppercase tracking-wider text-[var(--text-muted)]">{label}</div>
      <div className="flex items-baseline justify-between font-mono">
        <span className="text-sm font-bold text-[var(--text-primary)]">
          {beforeVal} → {afterVal}
        </span>
        <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300">{delta}</span>
      </div>
    </div>
  );
}

function CouplingMapSVG({ numQubits, edges }: { numQubits: number; edges: [number, number][] }) {
  const n = Math.max(1, numQubits);
  const w = 260;
  const h = 140;
  const cx = w / 2;
  const cy = h / 2;
  const r = Math.min(cx, cy) - 24;

  const coords = Array.from({ length: n }, (_, i) => {
    if (n === 1) return { x: cx, y: cy };
    const angle = (2 * Math.PI * i) / n - Math.PI / 2;
    return {
      x: cx + r * Math.cos(angle),
      y: cy + r * Math.sin(angle),
    };
  });

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-36 bg-[var(--bg-input)] rounded-lg border border-[var(--border)]">
      {edges.map(([u, v], idx) => {
        if (!coords[u] || !coords[v]) return null;
        return (
          <line
            key={idx}
            x1={coords[u].x}
            y1={coords[u].y}
            x2={coords[v].x}
            y2={coords[v].y}
            stroke="#38bdf8"
            strokeOpacity={0.5}
            strokeWidth={2}
          />
        );
      })}
      {coords.map((pt, i) => (
        <g key={i}>
          <circle cx={pt.x} cy={pt.y} r={11} fill="#7c3aed" stroke="#c4b5fd" strokeWidth={1.5} />
          <text
            x={pt.x}
            y={pt.y + 3.5}
            textAnchor="middle"
            fill="#ffffff"
            fontSize="9"
            fontFamily="monospace"
            fontWeight="bold"
          >
            q{i}
          </text>
        </g>
      ))}
    </svg>
  );
}
