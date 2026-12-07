import React, { useState, useCallback } from 'react';
import { api } from '../../api/commands';

export interface VariationalResult {
  mode: string;
  optimizer: string;
  seed: number;
  history: Array<{ iteration: number; energy: number; params: number[] }>;
  sweep: Array<{ theta: number; energy: number }>;
  landscape: { x_vals: number[]; y_vals: number[]; z_grid: number[][] };
  best_energy: number;
  best_params: number[];
  success: boolean;
}

export default function VariationalWorkbench() {
  const [mode, setMode] = useState<'vqe' | 'qaoa'>('vqe');
  const [optimizer, setOptimizer] = useState<string>('COBYLA');
  const [seed, setSeed] = useState<number>(42);
  const [maxIter, setMaxIter] = useState<number>(15);
  const [result, setResult] = useState<VariationalResult | null>(null);
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const handleRun = useCallback(async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runVariationalWorkbench(mode, seed, maxIter, optimizer);
      setResult(res);
    } catch (e: any) {
      setError(e?.message || String(e));
    } finally {
      setRunning(false);
    }
  }, [mode, optimizer, seed, maxIter]);

  return (
    <div className="flex flex-col h-full bg-[var(--bg-primary)] overflow-y-auto p-4 space-y-4 text-xs">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)]">
        <div>
          <h2 className="text-sm font-bold text-[var(--text-primary)]">Variational Quantum Workbench</h2>
          <p className="text-[11px] text-[var(--text-muted)]">
            Live optimizer trajectories, parameter sweeps, landscape heatmaps &amp; reproducible seeds
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Variational Algorithm"
            value={mode}
            onChange={(e) => setMode(e.target.value as 'vqe' | 'qaoa')}
            className="px-2 py-1.5 rounded bg-[var(--bg-input)] border border-[var(--border)] text-xs"
          >
            <option value="vqe">VQE (H2 Hamiltonian)</option>
            <option value="qaoa">QAOA (4-Node Max-Cut)</option>
          </select>

          <select
            aria-label="Variational Optimizer"
            value={optimizer}
            onChange={(e) => setOptimizer(e.target.value)}
            className="px-2 py-1.5 rounded bg-[var(--bg-input)] border border-[var(--border)] text-xs"
          >
            <option value="COBYLA">COBYLA</option>
            <option value="SPSA">SPSA</option>
            <option value="Parameter-Shift">Parameter-Shift GD</option>
            <option value="Nelder-Mead">Nelder-Mead</option>
          </select>

          <label className="flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
            Seed:
            <input
              type="number"
              aria-label="Variational Seed"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value) || 0)}
              className="w-16 px-2 py-1 rounded bg-[var(--bg-input)] border border-[var(--border)] font-mono"
            />
          </label>

          <label className="flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
            Steps:
            <input
              type="number"
              aria-label="Variational Steps"
              min={5}
              max={60}
              value={maxIter}
              onChange={(e) => setMaxIter(Math.max(5, Math.min(60, Number(e.target.value) || 15)))}
              className="w-14 px-2 py-1 rounded bg-[var(--bg-input)] border border-[var(--border)] font-mono"
            />
          </label>

          <button
            onClick={handleRun}
            disabled={running}
            className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white font-semibold disabled:opacity-50"
          >
            {running ? 'Optimizing...' : 'Run Optimization'}
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400">{error}</div>
      )}

      {result && (
        <>
          {/* Summary Stats */}
          <div className="grid grid-cols-3 gap-3 font-mono">
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)]">
              <div className="text-[10px] text-[var(--text-muted)] uppercase">Best Objective / Energy</div>
              <div className="text-sm font-bold text-emerald-400 mt-0.5">{result.best_energy.toFixed(5)}</div>
            </div>
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)]">
              <div className="text-[10px] text-[var(--text-muted)] uppercase">Optimal Parameters</div>
              <div className="text-sm font-bold text-violet-300 mt-0.5">
                [{result.best_params.map((p) => p.toFixed(3)).join(', ')}]
              </div>
            </div>
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)]">
              <div className="text-[10px] text-[var(--text-muted)] uppercase">Reproducible Seed</div>
              <div className="text-sm font-bold text-sky-400 mt-0.5">seed={result.seed}</div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Optimizer Convergence Plot */}
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-2">
              <h3 className="font-semibold text-[var(--text-primary)]">Optimizer Convergence Plot</h3>
              <LineChartSVG
                points={result.history.map((h) => ({ x: h.iteration, y: h.energy }))}
                stroke="#10b981"
                xLabel="Iteration"
              />
            </div>

            {/* 1D Parameter Sweep */}
            <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-2">
              <h3 className="font-semibold text-[var(--text-primary)]">1D Parameter Sweep (θ₀ ∈ [0, 2π])</h3>
              <LineChartSVG
                points={result.sweep.map((s) => ({ x: s.theta, y: s.energy }))}
                stroke="#8b5cf6"
                xLabel="θ₀ (rad)"
              />
            </div>
          </div>

          {/* 2D Loss Landscape Heatmap */}
          <div className="p-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-[var(--text-primary)]">2D Parameter Landscape Heatmap (θ₀ × θ₁)</h3>
              <span className="text-[10px] font-mono text-[var(--text-muted)]">
                Grid: {result.landscape.x_vals.length}×{result.landscape.y_vals.length}
              </span>
            </div>
            <LandscapeHeatmap grid={result.landscape.z_grid} />
          </div>
        </>
      )}
    </div>
  );
}

function LineChartSVG({
  points,
  stroke,
  xLabel,
}: {
  points: Array<{ x: number; y: number }>;
  stroke: string;
  xLabel: string;
}) {
  if (points.length === 0) return null;
  const w = 280;
  const h = 110;
  const pad = 12;
  const xs = points.map((p) => p.x);
  const ys = points.map((p) => p.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs) || minX + 1;
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys) === minY ? minY + 1 : Math.max(...ys);

  const pathD = points
    .map((pt, idx) => {
      const px = pad + ((pt.x - minX) / (maxX - minX || 1)) * (w - 2 * pad);
      const py = h - pad - ((pt.y - minY) / (maxY - minY || 1)) * (h - 2 * pad);
      return `${idx === 0 ? 'M' : 'L'} ${px.toFixed(1)} ${py.toFixed(1)}`;
    })
    .join(' ');

  return (
    <div className="space-y-1">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-32 bg-[var(--bg-input)] rounded border border-[var(--border)]">
        <path d={pathD} fill="none" stroke={stroke} strokeWidth={2} />
      </svg>
      <div className="flex justify-between font-mono text-[9px] text-[var(--text-muted)]">
        <span>{xLabel}: {minX.toFixed(2)}..{maxX.toFixed(2)}</span>
        <span>Range: {minY.toFixed(3)}..{maxY.toFixed(3)}</span>
      </div>
    </div>
  );
}

function LandscapeHeatmap({ grid }: { grid: number[][] }) {
  const flat = grid.flat();
  const minV = Math.min(...flat);
  const maxV = Math.max(...flat) === minV ? minV + 1 : Math.max(...flat);

  return (
    <div
      className="grid gap-1"
      style={{ gridTemplateColumns: `repeat(${grid[0]?.length || 1}, minmax(20px, 1fr))` }}
    >
      {grid.flatMap((row, r) =>
        row.map((val, c) => {
          const norm = (val - minV) / (maxV - minV); // 0 (best/low) -> 1 (high)
          const hue = Math.round(240 - norm * 200); // deep blue/emerald to warm red
          return (
            <div
              key={`${r}-${c}`}
              title={`E = ${val.toFixed(4)}`}
              className="h-6 rounded flex items-center justify-center font-mono text-[8px] text-white/90"
              style={{ backgroundColor: `hsl(${hue}, 75%, 42%)` }}
            >
              {val.toFixed(1)}
            </div>
          );
        })
      )}
    </div>
  );
}
