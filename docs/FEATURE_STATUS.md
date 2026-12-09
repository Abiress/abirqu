# AbirQu Feature Status Matrix

This document tracks the verified status of every SDK, Desktop IDE, and operational feature referenced in `README.md` and the build specification.

- **Working**: Implemented, tested in CI, and verified against expected outputs.
- **Partial**: Implemented in local/simulation/in-memory form only (not full production/hardware/enterprise service); limitations explicitly noted.
- **Disabled**: Intentionally raises `NotImplementedError` pending vetted third-party dependency replacement.
- **Planned**: Not implemented yet; scheduled in the launch roadmap.

| Feature | Category | Status | Scope & Honest Notes | Evidence / Test Name |
|---|---|---|---|---|
| **Circuit DSL & OpenQASM 2/3 / Quirk / Quantikz** | Core SDK | Working | Pure-Python circuit construction and unitary-verified (`1e-9`) round-trip import/export | `tests/test_unitary_roundtrip.py` |
| **Unified Execution (`QuantumRun`, `Sampler`, `Estimator`)** | Core SDK | Working | Sampling, Pauli estimation, and mitigation primitives on local simulators | `tests/test_comprehensive.py`, `tests/test_analytic_benchmarks.py` |
| **Statevector (`NumPySimulator`) & Simulation Engines** | Simulators | Working | NumPy, Clifford, MPS, TTN, Monte Carlo simulation engines (CPU; GPU optional) | `tests/test_comprehensive.py`, `tests/test_v1_2_1.py` |
| **NMR Quantum Simulator (`abirqu.nmr`)** | Simulators | Working | Classical ensemble simulation of chloroform/TCE/crotonic spin registers (simulation only) | `tests/test_nmr.py` |
| **Error Correction Codes & Decoders** | QEC | Working | Surface/Color/Stabilizer/Shor/Steane/LDPC codes and decoders on simulated syndrome data | `tests/test_qec.py` |
| **Visual Circuit Composer & Keyboard/A11y Mode** | Desktop IDE | Working | Canvas2D composer, arrow-key editing, ARIA labels, Okabe-Ito theme, `axe-core` verified | `gui/src/test/phase5_a11y.test.tsx` |
| **Run Panel (`RunPanel`)** | Desktop IDE | Working | Engine selection, shots, seed, background worker, cancel, per-engine qubit caps | `tests/test_run_panel_backend.py`, `gui/src/test/phase2_panels.test.tsx` |
| **Step-Through Debugger & Reduced Bloch Spheres** | Desktop IDE | Working | Gate-by-gate stepping, $\rho$, Bloch vectors verified to `1e-9` on Bell/GHZ/QFT(3)/Grover(2) | `tests/test_step_debugger.py`, `gui/src/test/phase2_panels.test.tsx` |
| **Noise Lab & Analytical TVD** | Desktop IDE | Working | Depolarizing, amplitude damping, and readout error TVD calculation | `tests/test_noise_lab.py` |
| **Circuit Analysis & Coupling-Map Diff** | Desktop IDE | Working | Exact depth, critical path, coupling-map SVG, transpilation diff | `tests/test_circuit_analysis.py` |
| **Results History & Export (CSV/JSON/`.ipynb`)** | Desktop IDE | Working | Local run history and notebook/CSV/JSON export | `gui/src/test/phase2_panels.test.tsx`, `gui/src/test/phase5_e2e.test.tsx` |
| **Interactive Tutorials (205 notebooks) & Algorithm Library** | Learning | Working | Subprocess code execution, answer checking, 12 parameterized templates | `tests/test_phase4_tutorials_library.py`, `tests/test_tutorials.py` |
| **Variational Workbench (VQE / QAOA)** | Learning | Working | Seeded optimizer curves, 1D parameter sweeps, 2D energy landscape | `tests/test_phase4_variational_nl2q.py` |
| **NL2Q Assistant (`AskQuantumPanel`)** | Learning | Partial | Opt-in, off by default, heuristic template matcher locally unless user supplies an LLM key; review-only (`AI-generated, verify`) | `tests/test_phase4_variational_nl2q.py` |
| **Plugin Host (`OutOfProcessPluginHost`)** | Plugins | Partial | Subprocess crash isolation and timeout for **trusted plugins only**; OS container/network sandbox not yet enforced | `tests/test_plugins_out_of_process.py` |
| **Hardware Provider Keychain & Cost Confirmation** | Hardware | Partial | 5 Supported adapters (Google/IonQ/IBM/AWS/Azure simulator/mock-tested) + 7 Planned ([PROVIDER_SUPPORT.md](PROVIDER_SUPPORT.md)); **0 verified on physical QPUs** | `tests/test_provider_contracts.py`, `gui/src/test/phase3_providers.test.tsx` |
| **Quantum Communication & Satellite QKD** | Space / QKD | Partial | Classical PRNG educational and link-budget planning simulator only (unvalidated against mission telemetry; not cryptographic keys) | `tests/test_quantum_communication.py`, `tests/test_pqc_qkd_readiness.py` |
| **Lattice Complexity Estimator (`LatticeSimulation`)** | Crypto | Partial | Educational algebra parameter-scale estimator only; NOT operational cryptography | `tests/test_pqc_qkd_readiness.py` |
| **Custom Exception Hierarchy (`abirqu.exceptions`)** | Operational | Working | Structured SDK error hierarchy (`AbirQuError`, `CircuitError`, etc.) | `tests/test_feature_status.py` |
| **Structured Logging (`abirqu.logging_config`)** | Operational | Working | Python stdlib logging helper (`setup_logging`) | `tests/test_feature_status.py` |
| **Deprecation Decorators (`abirqu._deprecated`)** | Operational | Working | `@deprecated`, `deprecated_alias`, `@experimental` warnings | `tests/test_feature_status.py` |
| **Local Audit Trail (`AuditLogger`)** | Operational | Partial | In-memory & optional local JSON file helper only; no tamper-evident server store or SIEM export | `tests/test_feature_status.py` |
| **Local RBAC (`RBACController`)** | Operational | Partial | In-memory Python role/permission map only; not enforced over multi-user IDE sessions or backend APIs | `tests/test_feature_status.py` |
| **Offline Local Execution** | Operational | Working | Desktop IDE, local simulators, 205 tutorials, and NIST PQC execute offline cleanly with network sockets blocked | `tests/test_offline_mode.py`, `gui/src/test/phase5_e2e.test.tsx` |
| **Opt-in Telemetry (`abirqu.telemetry`)** | Operational | Working | Disabled by default (`enabled=False`), strictly allowlisted anonymous schema; zero prompts, keys, circuits, or paths | `tests/test_telemetry.py` |
| **Offline Signed License Keys (`abirqu.licensing`)** | Operational | Working | Ed25519-signed `ABIRQU1.*` offline verification with grace period and zero network calls | `tests/test_licensing.py` |
| **PQC Crypto Inventory & CI Gate (`abirqu.crypto.inventory`)** | Crypto | Working | Scans code & CycloneDX BOMs for RSA/ECC/DH/DSA/SHA-1/keys against NIST IR 8547 (2030/2035), exports CSV/PDF, `--fail-on` CI exit codes | `tests/test_crypto_inventory.py` |
| **Quantum Resource Estimator (`abirqu.crypto.resources`)** | Crypto | Working | Literature-based fault-tolerant qubit/runtime estimator for RSA/ECC/AES (`estimate_only=True`) with mandatory hardware assumptions table | `tests/test_crypto_resources.py` |
| **Satellite Pass Planner & RF/Optical/Decoy Tools** | Space / QKD | Partial | TLE/J2 pass planner (`D3`), RF/optical Friis budgets (`D4`), Lo-Ma-Chen / Lim finite-key estimator (`D5`); `simulation_only=True`, `unvalidated_against_mission=True` | `tests/test_space_pass_planner.py`, `tests/test_rf_optical_link.py`, `tests/test_decoy_finite_key.py` |
| **BlindQuantumComputing (`abir_guard.py`)** | Crypto | Disabled | Client-side XOR obfuscation removed (`NotImplementedError`); use `CircuitProtector` (`ML-KEM-768 + AES-256-GCM`) for confidentiality | `tests/test_pqc_qkd_readiness.py` |
| **Vetted NIST PQC (`ML-KEM` / `ML-DSA` / `SLH-DSA`)** | Crypto | Working | Standards-compliant FIPS 203/204/205 backed by `pqcrypto==1.0.0` + `cryptography` AES-256-GCM; NIST ACVP vector verified | `tests/test_nist_acvp_vectors.py`, `tests/test_pqc_qkd_readiness.py` |
| **SSO / SAML Enterprise Authentication** | Operational | Planned | No SSO/SAML implementation exists in repo; planned for enterprise tier | — |
| **Air-Gapped Enterprise Bundle** | Operational | Planned | Commercial air-gapped installer packaging & business sign-off pending (`J1`, `F1`) | — |
| **Signed Desktop Installers & Auto-Updater** | Desktop | Planned | Unsigned CI builds run in GitHub Actions; Authenticode/Apple notarization & updater signing scheduled in `F1`–`F2` | — |
| **Independent Hardware Execution Evidence** | Hardware | Planned | Real QPU submission (`docs/hardware_evidence/`) pending `H1`–`H2` | — |
