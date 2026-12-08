"""Tests for release-readiness fixes: disabled toy PQC stubs, QKD/satellite physics, and docs."""

from pathlib import Path
import importlib.util
import sys
import types

import pytest

from abirqu.circuit import Circuit
from abirqu.cloud.abir_guard import (
    AbirGuard,
    BlindQuantumComputing,
    Dilithium2,
    Kyber768,
    Sphincs128f,
)
from abirqu.crypto import LatticeSimulation
from abirqu.gui.domain_handlers import (
    handle_circuit_decrypt,
    handle_circuit_encrypt,
    handle_pqc_keygen,
    handle_qcomm_satellite,
)
from abirqu.security import (
    AccessController,
    CircuitProtector,
    DilithiumKeyPair,
    DilithiumSignature,
    DilithiumSignatures,
    KyberCiphertext,
    KyberKEM,
    SPHINCSSignature,
    SPHINCSSignatures,
    sign_payload,
    verify_signature,
)


def test_toy_pqc_primitives_disabled():
    """All insecure toy PQC primitives in abirqu.security must raise NotImplementedError."""
    kem = KyberKEM(768)
    with pytest.raises(NotImplementedError):
        kem.generate_keypair()
    with pytest.raises(NotImplementedError):
        kem.encapsulate(b"pk")
    with pytest.raises(NotImplementedError):
        kem.decapsulate(KyberCiphertext(b"ct", b"ss"), b"sk")

    dil = DilithiumSignatures(2)
    with pytest.raises(NotImplementedError):
        dil.generate_keypair()
    with pytest.raises(NotImplementedError):
        dil.sign(b"msg", b"sk")
    with pytest.raises(NotImplementedError):
        dil.verify(b"msg", DilithiumSignature(b"sig"), b"pk")

    sph = SPHINCSSignatures(128)
    with pytest.raises(NotImplementedError):
        sph.generate_keypair()
    with pytest.raises(NotImplementedError):
        sph.sign(b"msg", b"sk")
    with pytest.raises(NotImplementedError):
        sph.verify(b"msg", SPHINCSSignature(b"sig"), b"pk")

    protector = CircuitProtector()
    with pytest.raises(NotImplementedError):
        protector.generate_keys()
    with pytest.raises(NotImplementedError):
        protector.encrypt_circuit(Circuit(1), b"pk")
    with pytest.raises(NotImplementedError):
        protector.decrypt_circuit({"ciphertext": b"", "iv": b"", "encapsulation": b""}, b"sk")

    ac = AccessController()
    ac.grant("alice", "editor")
    assert ac.can_read("alice") is True
    assert ac.can_write("alice") is True
    with pytest.raises(NotImplementedError):
        ac.sign_access_token("alice", DilithiumKeyPair(b"pk", b"sk"))
    with pytest.raises(NotImplementedError):
        ac.verify_access_token(b"alice:editor|sig", b"pk")

    with pytest.raises(NotImplementedError):
        sign_payload(b"payload", b"key")
    with pytest.raises(NotImplementedError):
        verify_signature(b"payload", "c2ln", b"key")


def test_abir_guard_pqc_primitives_disabled(monkeypatch):
    """All insecure toy PQC and stubbed BQC/firmware APIs in abirqu.cloud.abir_guard must raise NotImplementedError."""
    k = Kyber768()
    with pytest.raises(NotImplementedError):
        k.keygen()
    with pytest.raises(NotImplementedError):
        k.encapsulate(b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        k.decapsulate(b"\x00" * 32, b"\x00" * 64)

    d = Dilithium2()
    with pytest.raises(NotImplementedError):
        d.keygen()
    with pytest.raises(NotImplementedError):
        d.sign(b"msg", b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        d.verify(b"msg", b"\x00" * (Dilithium2.SIG_SIZE + 32), b"\x00" * 64)

    s = Sphincs128f()
    with pytest.raises(NotImplementedError):
        s.keygen()
    with pytest.raises(NotImplementedError):
        s.sign(b"msg", b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        s.verify(b"msg", b"\x00" * 96, b"\x00" * 64)

    bqc = BlindQuantumComputing()
    with pytest.raises(NotImplementedError):
        bqc.obfuscate_circuit(Circuit(1))
    with pytest.raises(NotImplementedError):
        bqc.decrypt_results({"0": 10}, "00")

    guard = AbirGuard()
    with pytest.raises(NotImplementedError):
        guard.check_permissions("user", "read")
    with pytest.raises(NotImplementedError):
        guard.verify_quantum_firmware("deadbeef")
    for algo in ("kyber", "dilithium", "sphincs"):
        with pytest.raises(NotImplementedError):
            guard.generate_keypair(algo)
    with pytest.raises(NotImplementedError):
        guard.encrypt_key_exchange(b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        guard.decrypt_key_exchange(b"\x00" * 32, b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        guard.sign(b"msg", b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        guard.verify(b"msg", b"\x00" * 128, b"\x00" * 64)
    with pytest.raises(NotImplementedError):
        guard.obfuscate_circuit(Circuit(1))

    qkd_sim = guard.simulate_qkd(num_bits=128)
    assert qkd_sim["simulation_only"] is True

    phases_dir = Path(__file__).resolve().parent.parent / "abirqu" / "phases"
    phase29_path = phases_dir / "phase29.py"
    if phase29_path.exists():
        phases_pkg = types.ModuleType("abirqu.phases")
        phases_pkg.__path__ = [str(phases_dir)]
        monkeypatch.setitem(sys.modules, "abirqu.phases", phases_pkg)
        spec = importlib.util.spec_from_file_location("abirqu.phases.phase29", phase29_path)
        assert spec is not None and spec.loader is not None
        phase29 = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(phase29)

        suite = phase29.PostQuantumSecuritySuite()
        with pytest.raises(NotImplementedError):
            suite.blind_compute({}, {})
        with pytest.raises(NotImplementedError):
            suite.key_exchange()
        assert suite.qkd(bits=64)["simulation_only"] is True

        env = phase29.SignedExecutionEnvelope()
        with pytest.raises(NotImplementedError):
            env.sign(b"payload")
        with pytest.raises(NotImplementedError):
            env.verify(b"payload", "sig")


def test_gui_pqc_handlers_disabled():
    with pytest.raises(NotImplementedError):
        handle_pqc_keygen({"scheme": "kyber"})
    with pytest.raises(NotImplementedError):
        handle_circuit_encrypt({"circuit_data": {"num_qubits": 2, "gates": []}})
    with pytest.raises(NotImplementedError):
        handle_circuit_decrypt({"ciphertext": "00", "nonce": "00", "digest": "00", "key": "00"})


def test_satellite_qkd_handler_realistic_zenith_and_noise_bound():
    resp = handle_qcomm_satellite({"altitude_km": 500, "elevation_deg": 90, "num_pulses": 1e9})
    assert "secure" not in resp
    assert resp["simulation_only"] is True
    assert resp["planning_estimate_only"] is True
    assert resp["distance_km"] == pytest.approx(500.0, abs=1e-6)
    assert resp["channel_loss_db"] < 40.0
    assert resp["qber"] < 0.05
    assert resp["within_key_rate_bound"] is True
    assert resp["planning_estimate_viable"] is True
    assert resp["key_length"] > 0

    noisy = handle_qcomm_satellite({
        "altitude_km": 500,
        "elevation_deg": 90,
        "num_pulses": 1e9,
        "dark_count_rate": 1e-3,
    })
    assert noisy["qber"] >= 0.11
    assert noisy["within_key_rate_bound"] is False
    assert noisy["planning_estimate_viable"] is False
    assert noisy["key_length"] == 0


def test_lattice_simulation_labeled_educational():
    lat = LatticeSimulation("Kyber768")
    assessment = lat.quantum_vulnerability_assessment()
    assert assessment["educational_only"] is True
    assert "FIPS 203" in assessment["recommendation"]


def test_readme_no_active_pqc_marketing_claims():
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
    assert "**Post-Quantum Security** |" not in readme
    assert "- **Post-quantum security**" not in readme
