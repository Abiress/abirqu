# AbirQu Offline Mode & First-Run Guide

AbirQu and AbirQu Studio IDE run **100% offline** for local quantum simulation, circuit composition, debugging, noise modeling, transpilation analysis, tutorials, and NIST PQC key/circuit protection (`pqcrypto==1.0.0`). Internet access is required **only** for optional remote QPU job submission and optional user-configured NL2Q LLM endpoints.

## First-Run Quickstart (Offline)

1. **Install or Launch**:
   - Python SDK: `pip install abirqu` (or offline wheel bundle inside the desktop app).
   - Desktop IDE: Open **AbirQu Studio IDE** (includes an embedded CPython 3.12 runtime on release bundles; no internet needed at launch, and telemetry is **off by default**).
2. **Build & Simulate Locally**:
   ```python
   from abirqu import Circuit
   from abirqu.backend import FastBackend

   bell = Circuit(2, "first_bell")
   bell.h(0)
   bell.cx(0, 1)
   res = FastBackend().run_circuit(bell, shots=1024)
   print(res["counts"])
   ```
3. **Interactive Learning Offline**:
   - Open the **Tutorials** panel to browse all 205 local tutorials (`share/abirqu/tutorials/*.md`) and run verification code locally without network calls.
4. **Offline Features vs Network-Dependent Features**:
   - **Works Completely Offline**: Visual composer, OpenQASM 2/3, Quirk/Quantikz, NumPy/Clifford/MPS/TTN/Monte Carlo simulation, Step-Through Debugger, Noise Lab, Circuit Analysis, All 205 Tutorials, Algorithm Library, Variational Workbench, NIST PQC (`ML-KEM`, `ML-DSA`, `SLH-DSA`), Crypto Inventory Scanner, Mock Cloud Provider contract tests.
   - **Requires Internet (Explicit User Opt-In)**: Submitting jobs to remote cloud QPUs (IBM, IonQ, Braket, Azure) or calling an external user-configured LLM API in Ask Quantum (`NL2Q`).
