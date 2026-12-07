import React from 'react';
import { describe, it, expect, beforeAll, afterAll, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { RealPythonBackendBridge } from './realBackendHelper';

const bridge = new RealPythonBackendBridge();

vi.mock('@tauri-apps/api/core', () => ({
  invoke: vi.fn((cmd: string, args?: any) => bridge.invokeTauri(cmd, args)),
}));

import HardwareSidebar from '../components/HardwareSidebar/HardwarePanel';
import JobDashboard from '../components/JobDashboard/JobPanel';
import { useCircuitStore } from '../stores/circuitStore';
import { useHardwareStore } from '../stores/hardwareStore';

describe('Phase 3 Providers & Jobs UI (Live Python server_headless.py Backend)', () => {
  beforeAll(async () => {
    await bridge.start();
  }, 20000);

  afterAll(() => {
    bridge.stop();
  });

  it('lists backends with queue lengths and untested-on-hardware labels, plus provider keychain auth & connection test', async () => {
    render(<HardwareSidebar serverReady={true} />);

    // Backends loaded from live Python server
    await waitFor(
      () => {
        expect(screen.getByText('IBM Fez (Heron r2)')).toBeInTheDocument();
        expect(screen.getByText('IonQ Aria-1')).toBeInTheDocument();
        expect(screen.getAllByText('untested on hardware').length).toBeGreaterThan(0);
      },
      { timeout: 10000 }
    );

    // Switch to Providers tab and save/test credential in keychain
    fireEvent.click(screen.getByRole('button', { name: /Providers \(/i }));
    await waitFor(() => {
      expect(screen.getByText('ionq')).toBeInTheDocument();
      expect(screen.getByText(/no plaintext files/i)).toBeInTheDocument();
    });

    const addButtons = screen.getAllByRole('button', { name: /Add Key|Update Key/i });
    fireEvent.click(addButtons[0]);

    const tokenInput = screen.getByPlaceholderText(/Paste API key \/ token/i);
    fireEvent.change(tokenInput, { target: { value: 'tok_live_secret_4321' } });
    fireEvent.click(screen.getByRole('button', { name: /Save to Keychain/i }));

    await waitFor(
      () => {
        expect(screen.getAllByText(/\*\*\*+4321/i).length).toBeGreaterThan(0);
      },
      { timeout: 10000 }
    );
  });

  it('requires explicit cost confirmation before submitting to paid/real hardware and updates JobDashboard', async () => {
    useCircuitStore.getState().loadFromTemplate({
      num_qubits: 2,
      gates: [
        { name: 'H', qubits: [0] },
        { name: 'CNOT', qubits: [0, 1] },
      ],
    });
    useHardwareStore.getState().selectBackend('ionq_aria');

    render(
      <div>
        <HardwareSidebar serverReady={true} />
        <JobDashboard />
      </div>
    );

    await waitFor(() => {
      expect(screen.getByText(/Estimate & Submit Job/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Estimate & Submit Job/i }));

    await waitFor(
      () => {
        expect(screen.getByText(/Confirm Real \/ Paid Hardware Submit/i)).toBeInTheDocument();
        expect(screen.getByText(/Est\. Cost: 10\.2400 credits/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );

    fireEvent.click(screen.getByRole('button', { name: /Confirm & Submit/i }));

    await waitFor(
      () => {
        expect(screen.getByText(/Submitted .* to ionq_aria/i)).toBeInTheDocument();
      },
      { timeout: 10000 }
    );
  });
});
