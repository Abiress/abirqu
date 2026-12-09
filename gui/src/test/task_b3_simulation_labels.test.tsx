import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';

vi.mock('@tauri-apps/api/core', () => ({
  invoke: vi.fn(async (cmd: string, args?: any) => {
    switch (cmd) {
      case 'get_frameworks':
        return { abirqu: { installed: true, version: '1.2.5' }, qiskit: { installed: false, version: '' } };
      case 'run_qiskit':
        return { counts: { '00': 512, '11': 512 }, backend: 'abirqu_numpy', framework: 'qiskit_fallback' };
      case 'run_qkd':
        return { sifted_length: 512, error_rate: 0.01, bell_violation: 0, secure: true, final_key: [1, 2, 3, 4] };
      case 'run_qcomm_satellite':
        return {
          distance_km: 500,
          channel_loss_db: 25.6,
          detection_rate: 0.0025,
          qber: 0.015,
          key_rate: 0.0011,
          key_length: 963,
          within_key_rate_bound: true,
          planning_estimate_viable: true,
          planning_estimate_only: true,
          simulation_only: true,
          unvalidated_against_mission: true,
        };
      case 'run_qcomm_bb84':
        return {
          distance_km: 50,
          channel_transmission: 0.1,
          surviving_pulses: 45,
          error_rate: 0.01,
          key_rate: 0.83,
          final_key_length: 37,
          secure: true,
        };
      case 'run_chemistry':
        return { estimated_energy: -75.024, energy_history: [-70.0, -73.0, -75.024] };
      case 'run_hhl':
        return Promise.reject(new Error('backend offline'));
      default:
        return {};
    }
  }),
}));

import FrameworkPanel from '../components/FrameworkPanel/FrameworkPanel';
import QCommPanel from '../components/QCommPanel/QCommPanel';
import SecurityPanel from '../components/SecurityPanel/SecurityPanel';
import MeasurementResults from '../components/MeasurementResults/MeasurementResults';
import DomainPanel from '../components/DomainPanel/DomainPanel';
import { useJobStore } from '../stores/jobStore';

describe('Task B3: Simulator-only UI results always show simulation labels', () => {
  beforeEach(() => {
    useJobStore.setState({ activeJobId: 'sim-b3', jobs: [{ job_id: 'sim-b3', backend: 'ibm_fez_sim', status: 'completed', shots: 100 } as any], results: { 'sim-b3': { counts: { '00': 50, '11': 50 }, backend: 'abirqu_simulator', shots: 100 } } as any });
  });

  it('FrameworkPanel result displays visible simulation label', async () => {
    render(<FrameworkPanel />);
    fireEvent.click(screen.getByRole('button', { name: /Qiskit/i }));
    fireEvent.click(screen.getByRole('button', { name: /Run on Qiskit/i }));
    await waitFor(() => {
      expect(screen.getByText(/Simulation \(abirqu_numpy\)/i)).toBeInTheDocument();
    });
  });

  it('QCommPanel BB84 and Satellite QKD results display visible simulation labels and never SECURE', async () => {
    render(<QCommPanel />);
    fireEvent.click(screen.getByRole('button', { name: /Run Protocol/i }));
    await waitFor(() => {
      expect(screen.getByText(/PRNG Simulation Only/i)).toBeInTheDocument();
      expect(screen.getByText(/SIMULATED: QBER OK/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Satellite QKD/i }));
    fireEvent.click(screen.getByRole('button', { name: /Run Protocol/i }));
    await waitFor(() => {
      expect(screen.getByText(/Simulation · Not Validated Against Missions/i)).toBeInTheDocument();
      expect(screen.getByText(/PLANNING ESTIMATE \(VIABLE\)/i)).toBeInTheDocument();
    });
  });

  it('SecurityPanel QKD result displays visible Simulation label instead of Channel Secure', async () => {
    render(<SecurityPanel />);
    fireEvent.click(screen.getByRole('button', { name: /QKD/i }));
    fireEvent.click(screen.getByRole('button', { name: /Run Key Exchange/i }));
    await waitFor(() => {
      expect(screen.getByText(/Simulation: QBER below threshold/i)).toBeInTheDocument();
    });
    expect(screen.queryByText(/^Channel Secure$/i)).toBeNull();
  });

  it('MeasurementResults displays visible Simulation badge for simulated backend results', () => {
    render(<MeasurementResults />);
    expect(screen.getByText(/Simulation \(abirqu_simulator\)/i)).toBeInTheDocument();
  });

  it('DomainPanel displays Simulation label and surfaces errors instead of fake random numbers', async () => {
    render(<DomainPanel />);
    fireEvent.click(screen.getByRole('button', { name: /Run VQE/i }));
    await waitFor(() => {
      expect(screen.getByText(/Simulation · VQE Estimator/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Space/i }));
    fireEvent.click(screen.getByRole('button', { name: /Solve Ax=b/i }));
    await waitFor(() => {
      expect(screen.getByText(/HHL simulation failed/i)).toBeInTheDocument();
    });
  });
});
