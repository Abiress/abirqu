import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import axe from 'axe-core';
import CircuitCanvas from '../components/CircuitCanvas/CircuitCanvas';
import RunPanel from '../components/RunPanel/RunPanel';
import StepDebugger from '../components/Debugger/StepDebugger';
import NoisePanel from '../components/NoisePanel/NoisePanel';
import HardwareSidebar from '../components/HardwareSidebar/HardwarePanel';
import { useCircuitStore } from '../stores/circuitStore';
import { useThemeStore } from '../stores/themeStore';

describe('Phase 5 Accessibility Suite (Keyboard Composer, ARIA, Color-Blind Theme, axe-core)', () => {
  it('supports keyboard-only circuit building, navigation, and deletion on CircuitCanvas', () => {
    useCircuitStore.getState().clearCircuit();
    useCircuitStore.getState().setNumQubits(2);

    render(<CircuitCanvas />);

    // Accessible gate button via role + aria-label
    const hBtn = screen.getByRole('button', { name: /Select Hadamard gate \(H\)/i });
    fireEvent.click(hBtn);
    expect(hBtn).toHaveAttribute('aria-pressed', 'true');

    // Focus composer grid
    const grid = screen.getByRole('application', { name: /Quantum Circuit Composer Grid/i });
    fireEvent.keyDown(grid, { key: 'Enter' });
    expect(useCircuitStore.getState().gates.length).toBe(1);
    expect(useCircuitStore.getState().gates[0].name).toBe('H');
    expect(useCircuitStore.getState().gates[0].qubits).toEqual([0]);

    // Move keyboard cursor down to q[1] and place a gate
    fireEvent.keyDown(grid, { key: 'ArrowDown' });
    expect(screen.getByText(/Cursor: q\[1\], col 0/i)).toBeInTheDocument();

    const cnotBtn = screen.getByRole('button', { name: /Select CNOT gate \(CNOT\)/i });
    fireEvent.click(cnotBtn);
    fireEvent.keyDown(grid, { key: ' ' });
    expect(useCircuitStore.getState().gates.length).toBe(2);

    // Delete gate using Delete key
    fireEvent.keyDown(grid, { key: 'Delete' });
    expect(useCircuitStore.getState().gates.length).toBe(1);
  });

  it('supports switching to colorblind high-contrast Okabe-Ito theme', () => {
    useThemeStore.getState().setTheme('colorblind');
    expect(document.documentElement.getAttribute('data-theme')).toBe('colorblind');
    useThemeStore.getState().setTheme('dark');
    expect(document.documentElement.getAttribute('data-theme')).toBeNull();
  });

  it('passes axe-core critical and serious accessibility checks across core panels', async () => {
    const { container } = render(
      <div>
        <CircuitCanvas />
        <RunPanel />
        <StepDebugger />
        <NoisePanel />
        <HardwareSidebar serverReady={false} />
      </div>
    );

    const results = await axe.run(container, {
      rules: {
        'color-contrast': { enabled: false }, // jsdom does not compute visual CSS variable contrast
      },
    });
    const seriousOrCritical = results.violations.filter(
      (v) => v.impact === 'critical' || v.impact === 'serious'
    );
    expect(seriousOrCritical).toEqual([]);
  });
});
