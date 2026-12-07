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


def test_tutorials_included_in_built_wheel_and_loadable_from_installed_prefix(tmp_path):
    """Build wheel and verify all 200+ tutorials are packaged and discovered from an installed prefix."""
    import subprocess
    import sys
    import zipfile
    from pathlib import Path
    import pytest
    from abirqu.gui.tutorials_runner import TutorialsManager

    pytest.importorskip("setuptools")
    pytest.importorskip("wheel")

    wheel_dir = tmp_path / "wheels"
    wheel_dir.mkdir()
    res = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-w", str(wheel_dir), "."],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"pip wheel failed:\n{res.stdout}\n{res.stderr}"
    wheels = list(wheel_dir.glob("abirqu-*.whl"))
    assert len(wheels) == 1

    extract_dir = tmp_path / "installed_prefix"
    with zipfile.ZipFile(wheels[0]) as zf:
        md_members = [m for m in zf.namelist() if m.endswith(".md") and "tutorials/" in m and not m.endswith("INDEX.md")]
        assert len(md_members) >= 200, f"Wheel missing tutorial files (found {len(md_members)})"
        # Extract data/share/abirqu/tutorials into temp prefix and point TutorialsManager at it
        target_tuts = extract_dir / "share" / "abirqu" / "tutorials"
        target_tuts.mkdir(parents=True)
        for m in md_members:
            dest = target_tuts / Path(m).name
            dest.write_bytes(zf.read(m))

    tm_installed = TutorialsManager(tutorials_dir=extract_dir / "share" / "abirqu" / "tutorials")
    assert len(tm_installed.list_tutorials()) >= 200
