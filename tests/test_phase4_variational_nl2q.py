"""Tests for Phase 4B: Opt-in NL2Q assistant and Variational Workbench (VQE/QAOA)."""
from abirqu.gui.server import QuantumServer


def test_nl2q_requires_opt_in_and_api_key_and_never_auto_executes():
    server = QuantumServer()

    # Off by default: rejected when opt_in=False
    r_disabled = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "Bell state",
        "opt_in": False,
        "api_key": "user-key-1234",
    })
    assert r_disabled["status"] == "error"
    assert "off by default" in r_disabled["error"]

    # Rejected when user API key missing
    r_nokey = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "Bell state",
        "opt_in": True,
        "api_key": "",
    })
    assert r_nokey["status"] == "error"
    assert "API key" in r_nokey["error"]

    # Succeeds when opted-in + key supplied; labeled 'AI-generated, verify', auto_executed=False
    r_ok = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "Create a 3-qubit GHZ circuit",
        "opt_in": True,
        "api_key": "user-key-1234",
    })
    assert r_ok["status"] == "ok"
    data = r_ok["data"]
    assert data["label"] == "AI-generated, verify"
    assert data["ai_generated"] is True
    assert data["auto_executed"] is False
    assert data["circuit"]["num_qubits"] == 3


def test_variational_workbench_vqe_qaoa_reproducible():
    server = QuantumServer()

    vqe1 = server.handle_request({
        "action": "run_variational_workbench",
        "mode": "vqe",
        "seed": 42,
        "max_iter": 10,
    })
    vqe2 = server.handle_request({
        "action": "run_variational_workbench",
        "mode": "vqe",
        "seed": 42,
        "max_iter": 10,
    })
    assert vqe1["status"] == "ok" and vqe2["status"] == "ok"
    assert vqe1["data"]["best_energy"] == vqe2["data"]["best_energy"]
    assert vqe1["data"]["history"] == vqe2["data"]["history"]
    assert len(vqe1["data"]["sweep"]) == 21
    assert len(vqe1["data"]["landscape"]["z_grid"]) == 9

    qaoa = server.handle_request({
        "action": "run_variational_workbench",
        "mode": "qaoa",
        "seed": 7,
        "max_iter": 8,
    })
    assert qaoa["status"] == "ok"
    assert qaoa["data"]["best_energy"] < -2.0
