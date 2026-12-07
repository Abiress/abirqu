# Changelog

All notable changes to **AbirQu** and **AbirQu Studio IDE** are documented in this file.

## [1.2.5] - 2026-12-08 (`ide-v2`)

### Added
- **IDE Protocol & Baseline (`Phase 0`)**:
  - Formalized JSON-RPC stdio / `127.0.0.1`-only protocol with per-session token (`docs/IDE_PROTOCOL.md`).
  - Documented 14-panel baseline inventory (`docs/IDE_BASELINE.md`) and cross-platform CI matrix (Linux, macOS, Windows).
- **Core Editing & Circuit Composition (`Phase 1`)**:
  - Multi-tab workspace, autosave recovery, command palette (`Ctrl+Shift+P`), Monaco Python/QASM diagnostics & completions.
  - Quirk URL import and LaTeX `quantikz` export with `$10^{-9}$` unitary equivalence round-trip verification.
- **Simulation, Debugger & Analysis (`Phase 2`)**:
  - `RunPanel`: Engine selector (`statevector`, `gpu`, `clifford`, `mps`, `ttn`, `monte_carlo`), shots, reproducible seed, background progress, Cancel, and per-engine qubit limit enforcement.
  - `StepDebugger`: Gate-by-gate stepping, breakpoints, phase-colored statevector amplitudes, density matrix $\rho = |\psi\rangle\langle\psi|$, exact vs sampled histogram, and per-qubit reduced Bloch vectors with purity/entanglement indicators (verified within $10^{-9}$ on Bell, GHZ, QFT(3), and Grover(2)).
  - `NoisePanel`: Depolarizing, amplitude damping, and analytical readout error models with Total Variation Distance ($\text{TVD}$) and calibration summary.
  - `CircuitAnalysisPanel`: Exact depth, gate counts, two-qubit counts, critical path reconstruction, coupling-map SVG visualization, and before/after transpilation diff.
  - `MeasurementResults`: Persistent run snapshot history (`localStorage`), side-by-side TVD comparison, and CSV / JSON / Jupyter Notebook (`.ipynb`) export.
- **Hardware & Providers (`Phase 3`)**:
  - OS Keychain credential storage (`abirqu/hardware/keychain.py`) rejecting plaintext files on disk and masking secrets.
  - Provider connection tests, queue depth display, shot cost estimation, explicit user confirmation gate for real/paid hardware, persistent SQLite job tracking, and strict `"untested on hardware"` vs `"verified on hardware"` labeling tied to `docs/hardware_evidence/`.
- **Learning & Productivity (`Phase 4`)**:
  - Interactive `TutorialsPanel` browsing all 205 markdown tutorials with isolated subprocess execution, answer checking, and progress tracking.
  - Parameterized `CircuitLibrary` covering 12 core algorithms (Bell, GHZ, QFT, Grover, Deutsch-Jozsa, Bernstein-Vazirani, QPE, VQE, QAOA, Teleportation, Bit-Flip QEC, Phase-Flip QEC) with explanations and verified expected results.
  - Opt-in `AskQuantumPanel` (NL2Q) disabled by default, requiring user-supplied API key, never auto-executing circuits, and labeling drafts `"AI-generated, verify"`.
  - `VariationalWorkbench` for VQE/QAOA with seeded optimization convergence curves, 1D parameter sweeps, and 2D landscape heatmaps.
  - Out-of-process sandboxed plugin host (`OutOfProcessPluginHost`) replacing in-process `exec`.
- **Quality, Performance & Security (`Phase 5`)**:
  - Vectorized `NumPySimulator` tensor operations reducing 25-qubit statevector run to ~1.06 s with 5.33 ms non-blocking dispatch (`docs/IDE_PERFORMANCE.md`).
  - Locked-down Tauri CSP in `gui/src-tauri/tauri.conf.json`, disabled unauthenticated auto-updater, workspace-sandboxed Rust file APIs, and clean dependency audits (`npm audit --omit=dev` & `cargo audit`).
  - Full keyboard-only circuit composer navigation (`Arrow` keys, `Enter`/`Space`, `Delete`), ARIA labels, Okabe-Ito color-blind-safe high-contrast theme, and `axe-core` accessibility verification.

### Security
- Hardened `SandboxedNamespace` against dunder traversal and builtin exposure.
- Enforced strict canonical workspace jail (`resolve_in_workspace`) handling non-existent paths and symlinks cleanly in `gui/src-tauri/src/commands.rs`.
- Removed synthetic hardware evidence files so no backend claims hardware verification without real job records.
