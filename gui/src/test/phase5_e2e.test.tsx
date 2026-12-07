import React from 'react';
import { describe, it, expect, beforeAll, afterAll, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { RealPythonBackendBridge } from './realBackendHelper';

const bridge = new RealPythonBackendBridge();

vi.mock('@tauri-apps/api/core', () => ({
  invoke: vi.fn((cmd: string, args?: any) => bridge.invokeTauri(cmd, args)),
}));

import App from '../App';
import { useCircuitStore } from '../stores/circuitStore';
import { useJobStore } from '../stores/jobStore';
import { useHardwareStore } from '../stores/hardwareStore';

describe('Phase 5 Full-IDE End-to-End Workflow (Live Python server_headless.py)', () => {
  beforeAll(async () => {
    await bridge.start();
  }, 20000);

  afterAll(() => {
    bridge.stop();
  });

  it('completes open file -> build circuit -> run -> debug -> export -> mock provider submit end-to-end', async () => {
    useCircuitStore.getState().clearCircuit();
    useCircuitStore.getState().setNumQubits(2);
    useJobStore.getState().clearJobs();

    render(<App />);

    // 1. Open workspace Explorer tab and verify real workspace files appear
    fireEvent.click(screen.getByRole('button', { name: /Explorer/i }));
    await waitFor(
      () => {
        expect(screen.getByText('+ File')).toBeInTheDocument();
        expect(screen.getByText('README.md')).toBeInTheDocument();
      },
      { timeout: 10000 }
    );

    // 2. Switch back to Circuit composer, verify 20q edit latency (< 100ms), then build Bell state via keyboard
    fireEvent.click(screen.getByRole('button', { name: /Circuit/i }));
    const t0 = performance.now();
    useCircuitStore.getState().setNumQubits(20);
    for (let q = 0; q < 20; q++) {
      useCircuitStore.getState().addGate('H', q);
    }
    const editLatencyMs = performance.now() - t0;
    expect(editLatencyMs).toBeLessThan(100);

    // Build 2-qubit Bell circuit via keyboard controls
    useCircuitStore.getState().clearCircuit();
    useCircuitStore.getState().setNumQubits(2);
    fireEvent.click(screen.getByRole('button', { name: /Select Hadamard gate \(H\)/i }));
    const grid = screen.getByRole('application', { name: /Quantum Circuit Composer Grid/i });
    fireEvent.keyDown(grid, { key: 'Enter' });
    fireEvent.click(screen.getByRole('button', { name: /Select CNOT gate \(CNOT\)/i }));
    fireEvent.keyDown(grid, { key: 'Enter' });
    expect(useCircuitStore.getState().gates.length).toBe(2);

    // 3. Run simulation on live Python RunPanel
    fireEvent.click(screen.getByRole('button', { name: /🚀\s*Run/i }));
    const execBtn = await screen.findByRole('button', { name: /Run on NumPy Statevector/i });
    fireEvent.click(execBtn);
    await waitFor(
      () => {
        const jobs = useJobStore.getState().jobs;
        expect(jobs.length).toBeGreaterThan(0);
        expect(useJobStore.getState().results[jobs[0].job_id]?.counts).toBeDefined();
      },
      { timeout: 10000 }
    );

    // 4. Step-Through Debugger right tab verifies Bell state amplitudes
    fireEvent.click(screen.getByRole('button', { name: 'Debugger' }));
    const jumpEnd = await screen.findByTitle('Jump to end');
    fireEvent.click(jumpEnd);
    await waitFor(
      () => {
        expect(screen.getByText('|00⟩')).toBeInTheDocument();
        expect(screen.getByText('|11⟩')).toBeInTheDocument();
      },
      { timeout: 10000 }
    );

    // 5. Export dialog opens cleanly
    fireEvent.click(screen.getByRole('button', { name: /Export/i }));
    expect(screen.getByText(/Export Research Report/i)).toBeInTheDocument();
    const closeBtns = screen.getAllByRole('button', { name: '✕' });
    fireEvent.click(closeBtns[closeBtns.length - 1]);

    // 6. Attempt dry-run submission on ionq_aria profile with explicit local-simulation confirmation
    fireEvent.click(screen.getByRole('button', { name: /HW/i }));
    useHardwareStore.getState().selectBackend('ionq_aria');
    const submitBtn = await screen.findByRole('button', { name: /Estimate & Submit Job/i });
    fireEvent.click(submitBtn);
    const confirmBtn = await screen.findByRole('button', { name: /Run Local Simulation/i });
    fireEvent.click(confirmBtn);
    await waitFor(
      () => {
        expect(screen.getByText(/LOCAL SIMULATION ONLY/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  }, 25000);
});
