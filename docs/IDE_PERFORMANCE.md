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
| **25-Qubit Run UI Responsiveness** | Non-blocking (< 100 ms dispatch) | **0.35 ms** median (max **0.50 ms** over 10 runs) | PASS | `execute` enqueues in memory & spawns worker immediately; SQLite persistence runs asynchronously in `_execute_job` (`WAL` mode) |
| **25-Qubit Statevector Completion** | CI ceiling `4.0 s + 25%` (`5.0 s`) | **585 ms** local (`1,910.94 ms` shared CI VM) | PASS | Vectorized `NumPySimulator` (`np.moveaxis`) on 25q ($2^{25}$ amplitudes) |
| **Peak RSS Memory (25-Qubit Run)** | Reported | **1,603.20 MB** | RECORDED | `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss` |

Automated CI regression checks (`performance-gate` job in `.github/workflows/ci.yml` + `tests/test_phase5_performance.py`) enforce a strict `1.25x` (`+25%`) ceiling above each documented baseline.

---

## 2. Engineering Notes

- `_handle_compile` constructs an `abirqu.Circuit`, executes `TranspilerPipeline` decomposition/transpilation, and computes real DAG depth (`_compute_circuit_metrics`) rather than copying the raw JSON gate array; benchmark runs pass `"bypass_cache": True` to avoid measuring dictionary cache hits.
- `_handle_execute` previously ran synchronous SQLite `COMMIT`/`fsync` persistence (`_persist_job`) on the calling thread before returning `job_id`, causing >100 ms dispatch spikes (`244 ms` observed on 2-core disk contention). Moving initial persistence to the background worker thread and enabling `PRAGMA journal_mode=WAL` reduced 25q dispatch latency to **0.22–0.50 ms**.
- Vectorizing `_apply_1q`, `cnot`, `cz`, `toffoli`, `swap`, and `get_probabilities` in `abirqu/numpy_sim.py` (`np.moveaxis` + `np.flatnonzero`) and limiting full statevector dict serialization in `abirqu/gui/server.py` to `num_qubits <= 10` keeps 25-qubit execution around **1.9 s** while preserving analytic benchmark accuracy within $10^{-9}$.
- Automated regression checks live in `tests/test_phase5_performance.py`.
