"""Phase 5 Performance Target Tests: Cold start <3s, 20q edit <100ms, 25q non-blocking run."""
import subprocess
import sys
import time
from abirqu.gui.server import QuantumServer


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
        assert elapsed_ms < 3000.0, f"Cold start too slow: {elapsed_ms:.1f} ms"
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
    assert elapsed_ms < 100.0, f"20-qubit compile exceeded 100ms: {elapsed_ms:.2f} ms"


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
    assert dispatch_ms < 100.0, f"Dispatch blocked main thread: {dispatch_ms:.2f} ms"

    job_id = resp["data"]["job_id"]
    deadline = time.perf_counter() + 15.0
    status = "pending"
    while time.perf_counter() < deadline:
        st = srv.handle_request({"action": "status", "job_id": job_id})
        status = st["data"]["status"]
        if status in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)

    assert status == "completed"
