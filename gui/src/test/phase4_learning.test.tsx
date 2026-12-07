import React from 'react';
import { describe, it, expect, beforeAll, afterAll, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { RealPythonBackendBridge } from './realBackendHelper';

const bridge = new RealPythonBackendBridge();

vi.mock('@tauri-apps/api/core', () => ({
  invoke: vi.fn((cmd: string, args?: any) => bridge.invokeTauri(cmd, args)),
}));

import TutorialsPanel from '../components/Tutorials/TutorialsPanel';
import LibrarySidebar from '../components/LibrarySidebar/CircuitLibrary';
import AskQuantumPanel from '../components/AskQuantumPanel/AskQuantumPanel';
import VariationalWorkbench from '../components/Variational/VariationalWorkbench';
import { useCircuitStore } from '../stores/circuitStore';

describe('Phase 4 Learning & Productivity (Live Python server_headless.py Backend)', () => {
  beforeAll(async () => {
    await bridge.start();
  }, 20000);

  afterAll(() => {
    bridge.stop();
  });

  it('TutorialsPanel loads 200+ tutorials, runs Python cell, and checks answer', async () => {
    render(<TutorialsPanel />);

    await waitFor(
      () => {
        expect(screen.getByText(/Tutorials \(205\)/i)).toBeInTheDocument();
        expect(screen.getByText(/Cell #1 \(Python\)/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );

    const runBtns = screen.getAllByRole('button', { name: /▶ Run Cell/i });
    fireEvent.click(runBtns[0]);

    await waitFor(
      () => {
        expect(screen.getByRole('button', { name: /Check My Answer/i })).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  });

  it('LibrarySidebar shows algorithm explanations, expected results, and parameterized insertion', async () => {
    render(<LibrarySidebar serverReady={true} />);

    await waitFor(
      () => {
        expect(screen.getByText('Bell State')).toBeInTheDocument();
        expect(screen.getByText(/Quantum Phase Estimation \(QPE\)/i)).toBeInTheDocument();
        expect(screen.getByText(/QAOA Max-Cut/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );

    const insertBtns = screen.getAllByRole('button', { name: /Insert into Composer/i });
    fireEvent.click(insertBtns[0]);

    await waitFor(() => {
      expect(useCircuitStore.getState().gates.length).toBeGreaterThan(0);
    });
  });

  it('AskQuantumPanel is off by default, requires opt-in + user key, and labels outputs AI-generated, verify without auto-executing', async () => {
    render(<AskQuantumPanel />);

    // Off by default
    expect(screen.getByText(/Disabled \(Default\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText('Natural language circuit prompt')).toBeDisabled();

    // Enable opt-in & enter key
    fireEvent.click(screen.getByLabelText('Enable NL2Q Assistant'));
    const keyInput = screen.getByLabelText('NL2Q API Key');
    fireEvent.change(keyInput, { target: { value: 'user-api-key-test' } });

    const promptInput = screen.getByLabelText('Natural language circuit prompt');
    fireEvent.change(promptInput, { target: { value: 'Create a 3-qubit GHZ circuit' } });
    fireEvent.click(screen.getByRole('button', { name: /Draft Circuit/i }));

    await waitFor(
      () => {
        expect(screen.getByText('AI-generated, verify')).toBeInTheDocument();
        expect(screen.getByText(/Review Only · Not Executed/i)).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Insert into Composer for Review/i })).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  });

  it('VariationalWorkbench runs seeded VQE optimization, sweep, and 2D landscape heatmap', async () => {
    render(<VariationalWorkbench />);

    fireEvent.click(screen.getByRole('button', { name: /Run Optimization/i }));

    await waitFor(
      () => {
        expect(screen.getByText('seed=42')).toBeInTheDocument();
        expect(screen.getByText(/Optimizer Convergence Plot/i)).toBeInTheDocument();
        expect(screen.getByText(/1D Parameter Sweep/i)).toBeInTheDocument();
        expect(screen.getByText(/2D Parameter Landscape Heatmap/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  });
});
