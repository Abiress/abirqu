# AbirQu Studio IDE — Measured Performance Report

**Date**: 2026-12-08  
**Branch**: `ide-v2` (commit `1040800` + vectorized `NumPySimulator`)  
**Platform**: Linux x86_64, Python 3.14.4, NumPy, Node v20.20.2

---

## 1. Measured Targets vs Observed Results

| Metric | Target | Measured Value | Status | Measurement Method |
|---|---|---|---|---|
| **Cold Start (`server_headless.py`)** | < 3,000 ms | **213.98 ms** median (`[225.96, 212.80, 213.98]` ms) | PASS | Subprocess spawn to `{"event": "ready"}` line over stdio |
| **20-Qubit Circuit Compile / Edit** | < 100 ms | **0.06 ms** (backend compile) | PASS | `QuantumServer.handle_request({"action": "compile", ...})` for 20q, 39 gates |
| **25-Qubit Run UI Responsiveness** | Non-blocking (< 100 ms dispatch) | **5.33 ms** main-thread dispatch | PASS | `execute` returns `job_id` immediately while worker thread runs |
| **25-Qubit Statevector Completion** | Background worker | **1,057.49 ms** (~1.06 s) | PASS | Vectorized `NumPySimulator` (`np.moveaxis`) on 25q ($2^{25}$ amplitudes) |
| **Peak RSS Memory (25-Qubit Run)** | Reported | **1,604.29 MB** | RECORDED | `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` |

---

## 2. Engineering Notes

- Prior to vectorization, `NumPySimulator` iterated `2**n` elements in pure Python loops and serialized all $2^{25}$ amplitude dicts in `_simulate_circuit`, causing slowdowns and high memory growth above ~20 qubits.
- Vectorizing `_apply_1q`, `cnot`, `cz`, `toffoli`, `swap`, and `get_probabilities` in `abirqu/numpy_sim.py` (`np.moveaxis` + `np.flatnonzero`) and limiting full statevector dict serialization in `abirqu/gui/server.py` to `num_qubits <= 10` reduced 25-qubit Bell execution from timeout/OOM to **1.06 s** while keeping analytic benchmarks exact within $10^{-9}$.
- Automated regression checks live in `tests/test_phase5_performance.py`.
