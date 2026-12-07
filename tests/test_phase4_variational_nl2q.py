"""Tests for Phase 4B: Opt-in NL2Q assistant and Variational Workbench (VQE/QAOA)."""
from abirqu.gui.server import QuantumServer


def test_nl2q_template_matcher_and_llm_honesty(monkeypatch):
    server = QuantumServer()

    # Off by default: rejected when opt_in=False
    r_disabled = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "Bell state",
        "opt_in": False,
    })
    assert r_disabled["status"] == "error"
    assert "off by default" in r_disabled["error"]

    # Default offline template matcher does NOT claim AI-generated and handles W-state & teleportation accurately
    r_w5 = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "W state on 5 qubits",
        "opt_in": True,
        "mode": "template_matcher",
    })
    assert r_w5["status"] == "ok"
    assert r_w5["data"]["ai_generated"] is False
    assert r_w5["data"]["mode"] == "template_matcher"
    assert "not AI-generated" in r_w5["data"]["label"]
    assert r_w5["data"]["circuit"]["num_qubits"] == 5

    r_tel = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "teleportation",
        "opt_in": True,
        "mode": "template_matcher",
    })
    assert r_tel["status"] == "ok"
    assert r_tel["data"]["circuit"]["num_qubits"] == 3
    assert "teleport" in r_tel["data"]["summary"].lower()

    # Unrecognized prompt does NOT fall back silently to a Bell circuit
    r_unknown = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "bake a chocolate cake",
        "opt_in": True,
        "mode": "template_matcher",
    })
    assert r_unknown["status"] == "error"
    assert "No offline template matches" in r_unknown["error"]

    # External LLM mode rejects short fake keys like "x"
    r_short = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "Bell state",
        "opt_in": True,
        "mode": "llm",
        "api_key": "x",
    })
    assert r_short["status"] == "error"
    assert "valid" in r_short["error"].lower()

    # External LLM mode actually attempts HTTPS API call and propagates 401 rather than faking AI
    import requests
    class _Fake401:
        status_code = 401
    monkeypatch.setattr(requests, "post", lambda *a, **k: _Fake401())
    r_llm_fail = server.handle_request({
        "action": "nl2q_generate",
        "prompt": "Bell state",
        "opt_in": True,
        "mode": "llm",
        "api_key": "sk-invalid-test-key",
    })
    assert r_llm_fail["status"] == "error"
    assert "HTTP 401" in r_llm_fail["error"]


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

    # Different optimizers must execute distinct algorithms and produce distinct trajectories
    cobyla = server.handle_request({
        "action": "run_variational_workbench",
        "mode": "vqe",
        "optimizer": "COBYLA",
        "seed": 42,
        "max_iter": 12,
    })
    spsa = server.handle_request({
        "action": "run_variational_workbench",
        "mode": "vqe",
        "optimizer": "SPSA",
        "seed": 42,
        "max_iter": 12,
    })
    pshift = server.handle_request({
        "action": "run_variational_workbench",
        "mode": "vqe",
        "optimizer": "Parameter-Shift",
        "seed": 42,
        "max_iter": 12,
    })
    assert cobyla["status"] == "ok" and spsa["status"] == "ok" and pshift["status"] == "ok"
    assert cobyla["data"]["history"] != spsa["data"]["history"]
    assert spsa["data"]["history"] != pshift["data"]["history"]
    assert cobyla["data"]["history"] != pshift["data"]["history"]
