"""Task I3: CI Performance Targets & 25%-Regression Budget Enforcement."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from abirqu.gui.server import QuantumServer

# Documented CI baselines & 25% maximum allowed regression thresholds
PERF_BASELINES = {
    "cold_start_ms": float(os.getenv("ABIRQU_PERF_BASELINE_COLD_START_MS", "2400.0")),
    "compile_20q_ms": float(os.getenv("ABIRQU_PERF_BASELINE_COMPILE_20Q_MS", "80.0")),
    "dispatch_25q_ms": float(os.getenv("ABIRQU_PERF_BASELINE_DISPATCH_25Q_MS", "80.0")),
    "run_25q_s": float(os.getenv("ABIRQU_PERF_BASELINE_RUN_25Q_S", "4.0")),
}
MAX_REGRESSION_RATIO = 1.25


def assert_within_regression_budget(metric: str, measured: float, baseline: float) -> None:
    limit = baseline * MAX_REGRESSION_RATIO
    assert measured <= limit, (
        f"Performance regression >25% on {metric}: measured={measured:.2f}, "
        f"baseline={baseline:.2f}, max_allowed={limit:.2f}"
    )


def test_regression_budget_rejects_over_25_percent_slowdown():
    assert_within_regression_budget("sample", 124.0, 100.0)
    with pytest.raises(AssertionError, match=">25%"):
        assert_within_regression_budget("sample", 126.0, 100.0)


def test_headless_cold_start_under_3_seconds():
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [sys.executable, "abirqu/gui/server_headless.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        ready_line = proc.stdout.readline()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert '"event": "ready"' in ready_line
        assert_within_regression_budget("cold_start_ms", elapsed_ms, PERF_BASELINES["cold_start_ms"])
    finally:
        proc.kill()
        proc.wait()


def test_20_qubit_compile_latency_under_100ms():
    srv = QuantumServer()
    c20 = {
        "num_qubits": 20,
        "gates": [{"name": "H", "qubits": [i]} for i in range(20)]
        + [{"name": "CNOT", "qubits": [i, i + 1]} for i in range(19)],
    }
    t0 = time.perf_counter()
    resp = srv.handle_request({"action": "compile", "circuit": c20, "bypass_cache": True})
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert resp["status"] == "ok"
    assert resp["data"]["total_gates"] == 39
    assert resp["data"]["depth"] == 20
    assert_within_regression_budget("compile_20q_ms", elapsed_ms, PERF_BASELINES["compile_20q_ms"])


def test_25_qubit_execute_non_blocking_and_completes():
    srv = QuantumServer()
    c25 = {
        "num_qubits": 25,
        "gates": [{"name": "H", "qubits": [0]}, {"name": "CNOT", "qubits": [0, 1]}],
    }
    t0 = time.perf_counter()
    resp = srv.handle_request({
        "action": "execute",
        "circuit": c25,
        "shots": 64,
        "simulator": "statevector",
    })
    dispatch_ms = (time.perf_counter() - t0) * 1000.0
    assert resp["status"] == "ok"
    assert_within_regression_budget("dispatch_25q_ms", dispatch_ms, PERF_BASELINES["dispatch_25q_ms"])

    job_id = resp["data"]["job_id"]
    deadline = time.perf_counter() + 15.0
    status = "pending"
    while time.perf_counter() < deadline:
        st = srv.handle_request({"action": "status", "job_id": job_id})
        status = st["data"]["status"]
        if status in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)

    total_s = time.perf_counter() - t0
    assert status == "completed"
    assert_within_regression_budget("run_25q_s", total_s, PERF_BASELINES["run_25q_s"])


def test_ci_enforces_performance_gate():
    ci = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "performance-gate:" in ci
    assert "tests/test_phase5_performance.py" in ci
