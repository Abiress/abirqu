# AbirQu Studio IDE — Measured Performance Report

**Date**: 2026-12-08  
**Branch**: `ide-v2`  
**Platform**: Linux x86_64, Python 3.14.4, NumPy, Node v20.20.2

---

## 1. Measured Targets vs Observed Results

| Metric | Target | Measured Value | Status | Measurement Method |
|---|---|---|---|---|
| **Cold Start (`server_headless.py`)** | < 3,000 ms | **529.38 ms** median (`[533.66, 482.96, 529.38]` ms) | PASS | Subprocess spawn to `{"event": "ready"}` line over stdio |
| **20-Qubit Uncached Backend Compile** | < 100 ms | **0.43 ms** median (`[0.66, 0.47, 0.42, 0.41, 0.43]` ms) | PASS | `QuantumServer.handle_request({"action": "compile", "bypass_cache": True, ...})` building `abirqu.Circuit(20)`, running `TranspilerPipeline.transpile()`, and computing DAG depth (`20`) and gate count (`39`) |
| **25-Qubit Run UI Responsiveness** | Non-blocking (< 100 ms dispatch) | **4.64 ms** main-thread dispatch | PASS | `execute` returns `job_id` immediately while worker thread runs |
| **25-Qubit Statevector Completion** | Background worker | **1,910.94 ms** (~1.91 s) | PASS | Vectorized `NumPySimulator` (`np.moveaxis`) on 25q ($2^{25}$ amplitudes) |
| **Peak RSS Memory (25-Qubit Run)** | Reported | **1,603.20 MB** | RECORDED | `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` |

---

## 2. Engineering Notes

- `_handle_compile` constructs an `abirqu.Circuit`, executes `TranspilerPipeline` decomposition/transpilation, and computes real DAG depth (`_compute_circuit_metrics`) rather than copying the raw JSON gate array; benchmark runs pass `"bypass_cache": True` to avoid measuring dictionary cache hits.
- Vectorizing `_apply_1q`, `cnot`, `cz`, `toffoli`, `swap`, and `get_probabilities` in `abirqu/numpy_sim.py` (`np.moveaxis` + `np.flatnonzero`) and limiting full statevector dict serialization in `abirqu/gui/server.py` to `num_qubits <= 10` keeps 25-qubit execution around **1.9 s** while preserving analytic benchmark accuracy within $10^{-9}$.
- Automated regression checks live in `tests/test_phase5_performance.py`.
