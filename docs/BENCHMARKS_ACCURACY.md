# Quantum Algorithm Accuracy Benchmarks & Tolerances

Every benchmark below is verified continuously in CI by [`tests/test_analytic_benchmarks.py`](../tests/test_analytic_benchmarks.py) and the `validate-algorithms` CI job.

| Algorithm / Problem | Reference Standard | Measured Model Output | Accepted Tolerance | Test Function |
|---|---|---|---|---|
| **Bell State (2 qubits)** | Analytic `(|00⟩ + |11⟩)/√2` | `|ψ[0]| = |ψ[3]| = 1/√2`, others `0` | `< 1e-9` statevector amplitude error | `test_bell_state_analytic_amplitudes` |
| **GHZ State (3 qubits)** | Analytic `(|000⟩ + |111⟩)/√2` | `|ψ[0]| = |ψ[7]| = 1/√2`, others `0` | `< 1e-9` statevector amplitude error | `test_ghz_state_analytic_amplitudes` |
| **QFT (3 qubits on \|000⟩)** | Analytic uniform `1/√8` amplitudes | `|ψ[i]| = 1/√8` for `i = 0..7` | `< 1e-9` statevector amplitude error | `test_qft3_analytic_amplitudes` |
| **Grover Search (2 qubits, target \|11⟩)** | Analytic single-iteration deterministic `|11⟩` | `|ψ[3]| = 1.0`, others `0` | `< 1e-9` statevector amplitude error | `test_grover2_analytic_amplitudes` |
| **VQE on H₂ (STO-3G, 0.74 Å)** | Published FCI ground state (`-1.137270 Ha`) | `-1.136095 Ha` (`run_vqe_h2(seed=42)`) | `< 0.0016 Ha` (1 kcal/mol chemical accuracy) | `test_vqe_h2_chemical_accuracy` |
