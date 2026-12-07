"""Tests for Phase 2.4 Circuit Analysis: depth, gate counts, 2Q counts, critical path, and transpile diff."""
from abirqu.gui.server import QuantumServer


def test_circuit_analysis_metrics_and_critical_path():
    server = QuantumServer()
    # Parallel H on q0 and q1 (layer 1), then CNOT(0, 1) (layer 2), then X(1) (layer 3)
    circuit = {
        "num_qubits": 3,
        "gates": [
            {"name": "H", "qubits": [0]},
            {"name": "H", "qubits": [1]},
            {"name": "CNOT", "qubits": [0, 1]},
            {"name": "X", "qubits": [1]},
        ],
    }

    res = server._handle_analyze_circuit({"circuit": circuit, "target": "ibm", "optimization_level": 1})
    assert res["success"] is True

    before = res["before"]
    assert before["depth"] == 3
    assert before["total_gates"] == 4
    assert before["single_qubit_gates"] == 3
    assert before["two_qubit_gates"] == 1
    assert before["gate_counts"] == {"H": 2, "CNOT": 1, "X": 1}

    # Critical path must have length 3 ending on X(1) at layer 3
    cp = before["critical_path"]
    assert len(cp) == 3
    assert cp[-1]["name"] == "X"
    assert cp[-1]["layer"] == 3

    # IBM decomposes H -> RZ, RX, RZ and CNOT -> RY, CNOT, RY
    after = res["after"]
    assert after["total_gates"] > before["total_gates"]
    assert res["diff"]["total_gates_delta"] == after["total_gates"] - before["total_gates"]
    assert res["diff"]["depth_delta"] == after["depth"] - before["depth"]
    assert res["coupling_map"]["num_qubits"] >= 3
    assert len(res["coupling_map"]["edges"]) > 0


def test_circuit_analysis_coupling_map_topologies():
    server = QuantumServer()
    circuit = {
        "num_qubits": 4,
        "gates": [
            {"name": "H", "qubits": [0]},
            {"name": "CNOT", "qubits": [0, 3]},
        ],
    }

    # Linear chain (Rigetti) on 4 qubits has 3 edges: (0,1), (1,2), (2,3)
    rigetti = server._handle_analyze_circuit({"circuit": circuit, "target": "rigetti", "optimization_level": 1})
    assert rigetti["coupling_map"]["topology"] == "Linear Chain"
    assert len(rigetti["coupling_map"]["edges"]) == 3

    # All-to-all (IonQ) on 4 qubits has 6 edges
    ionq = server._handle_analyze_circuit({"circuit": circuit, "target": "ionq", "optimization_level": 1})
    assert ionq["coupling_map"]["topology"] == "All-to-All"
    assert len(ionq["coupling_map"]["edges"]) == 6
