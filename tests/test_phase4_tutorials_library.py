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
    """Build wheel, install with `pip install --target <sp>`, and verify discovery outside the repo."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    import pytest

    import shutil
    pytest.importorskip("setuptools")
    pytest.importorskip("wheel")
    from setuptools import build_meta

    wheel_dir = tmp_path / "wheels"
    wheel_dir.mkdir()
    try:
        wheel_name = build_meta.build_wheel(str(wheel_dir))
    finally:
        shutil.rmtree("build", ignore_errors=True)
    wheel_path = wheel_dir / wheel_name
    assert wheel_path.is_file()

    # Exact desktop-bundle layout: pip install --no-deps --target <site-packages> wheel.whl
    site_packages = tmp_path / "bundle_site_packages"
    inst = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--no-cache-dir",
            "--no-deps",
            "--no-build-isolation",
            "--target",
            str(site_packages),
            str(wheel_path),
        ],
        capture_output=True,
        text=True,
    )
    assert inst.returncode == 0, f"pip install --target failed:\n{inst.stdout}\n{inst.stderr}"

    expected_dir = site_packages / "share" / "abirqu" / "tutorials"
    assert expected_dir.is_dir(), f"Expected tutorials in {expected_dir}"

    # Run from an isolated empty directory with PYTHONPATH=<site_packages> (no repo fallback)
    probe_dir = tmp_path / "empty_cwd"
    probe_dir.mkdir()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(site_packages)
    check = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import pathlib\n"
                "from abirqu.gui.tutorials_runner import TutorialsManager\n"
                "tm = TutorialsManager()\n"
                "items = tm.list_tutorials()\n"
                "print(len(items), pathlib.Path(tm.tutorials_dir))\n"
                "assert len(items) >= 200\n"
            ),
        ],
        cwd=str(probe_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    assert check.returncode == 0, f"Installed TutorialsManager failed:\n{check.stdout}\n{check.stderr}"
    assert str(expected_dir) in check.stdout


def test_ci_tutorials_job_runs_all_tutorials_from_wheel():
    from pathlib import Path
    ci = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "python -m pytest tests/test_tutorials.py" in ci
    assert "pip install dist/*.whl" in ci
    assert "tests/test_tutorials.py 1 100" not in ci
