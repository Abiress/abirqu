import React from 'react';
import { describe, it, expect, beforeAll, afterAll, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { RealPythonBackendBridge } from './realBackendHelper';

const bridge = new RealPythonBackendBridge();

vi.mock('@tauri-apps/api/core', () => ({
  invoke: vi.fn((cmd: string, args?: any) => bridge.invokeTauri(cmd, args)),
}));

import RunPanel from '../components/RunPanel/RunPanel';
import StepDebugger from '../components/Debugger/StepDebugger';
import NoisePanel from '../components/NoisePanel/NoisePanel';
import CircuitAnalysisPanel from '../components/CircuitAnalysis/CircuitAnalysisPanel';
import MeasurementResults from '../components/MeasurementResults/MeasurementResults';
import { useCircuitStore } from '../stores/circuitStore';
import { useHardwareStore } from '../stores/hardwareStore';
import { useJobStore, formatRunAsCSV, formatRunAsNotebook } from '../stores/jobStore';

describe('Phase 2 Panels Suite (Live Python server_headless.py Backend)', () => {
  beforeAll(async () => {
    await bridge.start();
  }, 20000);

  afterAll(() => {
    bridge.stop();
  });

  it('Feature 1: RunPanel executes a real Bell circuit on Python NumPySimulator and enforces qubit limits', async () => {
    useJobStore.getState().clearJobs();
    useJobStore.getState().clearSavedRuns();
    useCircuitStore.getState().loadFromTemplate({
      num_qubits: 2,
      gates: [
        { name: 'H', qubits: [0] },
        { name: 'CNOT', qubits: [0, 1] },
      ],
    });

    render(<RunPanel />);

    expect(screen.getByText('Limit: ≤28q')).toBeInTheDocument();
    expect(screen.getByText('Limit: ≤1000q')).toBeInTheDocument();

    const runBtn = screen.getByRole('button', { name: /Run on NumPy Statevector/i });
    fireEvent.click(runBtn);

    await waitFor(
      () => {
        const jobs = useJobStore.getState().jobs;
        expect(jobs.length).toBeGreaterThan(0);
        const latestRes = useJobStore.getState().results[jobs[0].job_id];
        expect(latestRes).toBeDefined();
        expect(latestRes.counts).toBeDefined();
        const total = Object.values(latestRes.counts as Record<string, number>).reduce((a, b) => a + b, 0);
        expect(total).toBe(1024);
        // Only Bell states |00> and |11> should appear
        expect((latestRes.counts['01'] || 0) + (latestRes.counts['10'] || 0)).toBe(0);
      },
      { timeout: 10000 }
    );

    // Check refusal when exceeding engine limit (28q for statevector)
    useCircuitStore.getState().setNumQubits(30);
    await waitFor(() => {
      expect(screen.getByText(/Qubit Limit Exceeded/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Run on NumPy Statevector/i })).toBeDisabled();
    });
    useCircuitStore.getState().setNumQubits(2);
  });

  it('Feature 2: StepDebugger displays live Python amplitudes, Bloch entanglement, and density matrix rho', async () => {
    useCircuitStore.getState().loadFromTemplate({
      num_qubits: 2,
      gates: [
        { name: 'H', qubits: [0] },
        { name: 'CNOT', qubits: [0, 1] },
      ],
    });

    render(<StepDebugger />);

    // Step forward twice (H then CNOT) using the real backend
    fireEvent.click(screen.getByTitle('Jump to end'));

    await waitFor(
      () => {
        expect(screen.getByText('|00⟩')).toBeInTheDocument();
        expect(screen.getByText('|11⟩')).toBeInTheDocument();
        expect(screen.getAllByText(/α = \+0\.7071/i).length).toBe(2);
        expect(screen.getAllByText(/Purity: 50\.0%/i).length).toBe(2);
        expect(screen.getAllByText(/Entanglement: 100\.0%/i).length).toBe(2);
      },
      { timeout: 10000 }
    );

    // Switch to Density Matrix view
    fireEvent.click(screen.getByRole('button', { name: 'ρ' }));
    await waitFor(() => {
      expect(screen.getByText(/Matrix dimension: 4×4/i)).toBeInTheDocument();
      expect(screen.getByText(/Tr\(ρ\) = 1\.0000/i)).toBeInTheDocument();
    });
  });

  it('Feature 3: NoisePanel computes real analytic TVD and calibration fidelity metrics via Python', async () => {
    useCircuitStore.getState().loadFromTemplate({
      num_qubits: 2,
      gates: [
        { name: 'H', qubits: [0] },
        { name: 'CNOT', qubits: [0, 1] },
      ],
    });
    useHardwareStore.getState().setNoiseConfig({
      enabled: true,
      depolarizing: 0.05,
      amplitudeDamping: 0.01,
      phaseDamping: 0.01,
      readoutError: 0.02,
    });

    render(<NoisePanel />);

    await waitFor(
      () => {
        expect(screen.getByText(/Total Variation Distance/i)).toBeInTheDocument();
        expect(screen.getByText(/TVD = 0\./i)).toBeInTheDocument();
        expect(screen.getByText(/F_gate/i)).toBeInTheDocument();
        expect(screen.getByText(/96\.3%/i)).toBeInTheDocument();
        expect(screen.getByText(/98\.0%/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  });

  it('Feature 4: CircuitAnalysisPanel displays depth, critical path, coupling map SVG, and transpile diff', async () => {
    useCircuitStore.getState().loadFromTemplate({
      num_qubits: 3,
      gates: [
        { name: 'H', qubits: [0] },
        { name: 'CNOT', qubits: [0, 1] },
        { name: 'X', qubits: [2] },
      ],
    });

    render(<CircuitAnalysisPanel />);

    await waitFor(
      () => {
        expect(screen.getByText(/Circuit Analysis & Transpile Preview/i)).toBeInTheDocument();
        expect(screen.getByText(/Length: 2 layers/i)).toBeInTheDocument();
        expect(screen.getByText(/Coupling Map Topology/i)).toBeInTheDocument();
        expect(screen.getByText(/Transpilation Diff \(Before vs After\)/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  });

  it('Feature 5: MeasurementResults supports local run history, side-by-side comparison, and CSV/Notebook export', async () => {
    useJobStore.getState().clearSavedRuns();
    const snapA = useJobStore.getState().saveRunSnapshot({
      label: 'Ideal Bell',
      backend: 'abirqu_simulator',
      simulator: 'statevector',
      shots: 1000,
      seed: 42,
      versions: { sdk: '1.2.5', gui: '1.2.5' },
      circuit: { num_qubits: 2, gates: [{ name: 'H', qubits: [0] }, { name: 'CNOT', qubits: [0, 1] }] },
      counts: { '00': 500, '11': 500 },
      probabilities: { '00': 0.5, '11': 0.5 },
    });
    const snapB = useJobStore.getState().saveRunSnapshot({
      label: 'Biased Bell',
      backend: 'abirqu_simulator',
      simulator: 'statevector',
      shots: 1000,
      seed: 99,
      versions: { sdk: '1.2.5', gui: '1.2.5' },
      circuit: { num_qubits: 2, gates: [{ name: 'H', qubits: [0] }, { name: 'CNOT', qubits: [0, 1] }] },
      counts: { '00': 700, '11': 300 },
      probabilities: { '00': 0.5, '11': 0.5 },
    });

    useJobStore.getState().setActiveJob(snapA.id);
    useJobStore.getState().setResults(snapA.id, {
      counts: snapA.counts,
      probabilities: snapA.probabilities,
      shots: snapA.shots,
    });

    render(<MeasurementResults />);
    expect(screen.getByText(/Distribution \(Sampled vs Exact\)/i)).toBeInTheDocument();

    // Switch to History
    fireEvent.click(screen.getByRole('button', { name: /History \(2\)/i }));
    expect(screen.getByText('Ideal Bell')).toBeInTheDocument();
    expect(screen.getByText('Biased Bell')).toBeInTheDocument();

    // Switch to Compare
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }));
    expect(screen.getByText(/TVD = 0\.2000/i)).toBeInTheDocument();

    // Verify CSV and Notebook export formatting
    const csv = formatRunAsCSV(snapA);
    expect(csv).toContain('state,count,sampled_prob,exact_prob');
    expect(csv).toContain('00,500,0.500000,0.500000');

    const nb = JSON.parse(formatRunAsNotebook(snapA));
    expect(nb.nbformat).toBe(4);
    expect(nb.cells.length).toBe(3);
    expect(nb.cells[1].source.join('')).toContain('abirqu.Circuit(2)');
  });
});
