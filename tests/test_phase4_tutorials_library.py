"""Tests for Phase 4A: Interactive Tutorials runner & Parameterized Algorithm Library."""
from abirqu.gui.server import QuantumServer
from abirqu.gui.circuit_library import CircuitLibraryPanel


REQUIRED_ALGORITHMS = [
    "bell_state",
    "ghz_state",
    "qft_3qubit",
    "grover_2qubit",
    "deutsch_jozsa",
    "bernstein_vazirani",
    "phase_estimation",
    "vqe_ansatz",
    "qaoa_maxcut",
    "quantum_teleportation",
    "bit_flip_code",
    "phase_flip_code",
]


def test_algorithm_library_coverage_and_parameterization():
    lib = CircuitLibraryPanel()
    for alg_id in REQUIRED_ALGORITHMS:
        tmpl = lib.get_template(alg_id)
        assert tmpl is not None, f"Missing algorithm template: {alg_id}"
        assert tmpl.explanation, f"{alg_id} missing explanation"
        assert tmpl.expected_result, f"{alg_id} missing verified expected_result"

    # Parameterized generation
    server = QuantumServer()
    ghz4 = server.handle_request({
        "action": "generate_library_circuit",
        "template_id": "ghz_state",
        "params": {"num_qubits": 4},
    })
    assert ghz4["status"] == "ok"
    assert ghz4["data"]["num_qubits"] == 4
    assert len(ghz4["data"]["gates"]) == 4


def test_tutorials_discovery_execution_and_answer_check():
    server = QuantumServer()
    listed = server.handle_request({"action": "list_tutorials"})
    assert listed["status"] == "ok"
    assert listed["data"]["total"] >= 200

    first_id = listed["data"]["tutorials"][0]["id"]
    detail = server.handle_request({"action": "get_tutorial", "tutorial_id": first_id})
    assert detail["status"] == "ok"
    assert len(detail["data"]["cells"]) >= 1

    run_res = server.handle_request({
        "action": "run_tutorial_cell",
        "code": "import abirqu\nc = abirqu.Circuit(2)\nc.h(0); c.cnot(0, 1)\nprint('BELL_OK', len(c.gates))",
    })
    assert run_res["status"] == "ok"
    assert run_res["data"]["success"] is True
    assert "BELL_OK 2" in run_res["data"]["stdout"]

    chk = server.handle_request({
        "action": "check_tutorial_answer",
        "tutorial_id": first_id,
        "code": "print('BELL_OK')",
        "expected_substring": "BELL_OK",
    })
    assert chk["status"] == "ok"
    assert chk["data"]["passed"] is True
