"""Tests for Phase 4B: Opt-in NL2Q assistant and Variational Workbench (VQE/QAOA)."""
import pytest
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

    # Verify W-state template gives exact 1/n probability on each one-hot state for n = 2..12
    import numpy as np
    import abirqu
    for n in range(2, 13):
        resp_w = server.handle_request({
            "action": "nl2q_generate",
            "prompt": f"W state on {n} qubits",
            "opt_in": True,
            "mode": "template_matcher",
        })
        assert resp_w["status"] == "ok"
        c_data = resp_w["data"]["circuit"]
        assert c_data["num_qubits"] == n
        circ = abirqu.Circuit(n)
        for g in c_data["gates"]:
            circ.add_gate(g["name"], g["qubits"], g.get("params"))
        probs = abirqu.NumPySimulator(n).run_circuit(circ)
        one_hot = {"0" * i + "1" + "0" * (n - 1 - i) for i in range(n)}
        for bs in one_hot:
            assert probs.get(bs, 0.0) == pytest.approx(1.0 / n, abs=1e-9), f"W({n}) state {bs} wrong prob {probs.get(bs)}"
        non_one_hot = sum(p for bs, p in probs.items() if bs not in one_hot)
        assert non_one_hot == pytest.approx(0.0, abs=1e-9)

    # Verify Teleportation template includes correction gates and faithfully teleports arbitrary states to q[2]
    tel_gates = r_tel["data"]["circuit"]["gates"]
    assert {"name": "CNOT", "qubits": [1, 2]} in tel_gates
    assert {"name": "CZ", "qubits": [0, 2]} in tel_gates
    for theta, phi in [(0.73, 0.41), (1.85, -0.9), (np.pi, 0.0)]:
        # Reference single-qubit density matrix of Ry(theta) followed by Rz(phi) on |0>
        c_ref = abirqu.Circuit(1)
        c_ref.ry(0, theta)
        c_ref.rz(0, phi)
        s_ref = abirqu.NumPySimulator(1)
        s_ref.run_circuit(c_ref)
        psi_ref = s_ref.get_state_vector()
        rho_ref = np.outer(psi_ref, psi_ref.conj())

        # Full 3-qubit teleportation circuit starting from |psi> on q[0]
        c_tp = abirqu.Circuit(3)
        c_tp.ry(0, theta)
        c_tp.rz(0, phi)
        for g in tel_gates:
            if g["name"].upper() != "MEASURE":
                c_tp.add_gate(g["name"], g["qubits"], g.get("params"))
        s_tp = abirqu.NumPySimulator(3)
        s_tp.run_circuit(c_tp)
        sv = s_tp.get_state_vector()
        # Reduced density matrix of q[2] (in NumPySimulator tensor ordering, qubit k is axis (n - 1 - k),
        # so reshape (2, 2, 2) has axes (q2, q1, q0); trace over axes (1, 2))
        sv_t = sv.reshape(2, 2, 2)
        rho_q2 = np.einsum("ijk,ljk->il", sv_t, sv_t.conj())
        np.testing.assert_allclose(rho_q2, rho_ref, atol=1e-9)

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
