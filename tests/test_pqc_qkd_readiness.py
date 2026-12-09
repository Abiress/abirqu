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


def test_fips_pqc_primitives_roundtrip():
    """ML-KEM (FIPS 203), ML-DSA (FIPS 204), SLH-DSA (FIPS 205), CircuitProtector, and AccessController work cleanly."""
    for level in (512, 768, 1024):
        kem = KyberKEM(level)
        kp = kem.generate_keypair()
        enc = kem.encapsulate(kp.public_key)
        ss = kem.decapsulate(enc, kp.secret_key)
        assert ss == enc.shared_secret and len(ss) == 32

    for level in (44, 65, 87):
        dil = DilithiumSignatures(level)
        kp = dil.generate_keypair()
        sig = dil.sign(b"msg", kp.secret_key)
        assert dil.verify(b"msg", sig, kp.public_key) is True

    for level in (128, 192, 256):
        sph = SPHINCSSignatures(level)
        kp = sph.generate_keypair()
        sig = sph.sign(b"msg", kp.secret_key)
        assert sph.verify(b"msg", sig, kp.public_key) is True

    protector = CircuitProtector(768)
    kp = protector.generate_keys()
    circ = Circuit(2, "secret_bell")
    circ.h(0)
    circ.cx(0, 1)
    bundle = protector.encrypt_circuit(circ, kp.public_key)
    assert "ML-KEM-768+AES-256-GCM" == bundle["algorithm"]
    restored = protector.decrypt_circuit(bundle, kp.secret_key)
    assert restored.num_qubits == 2 and len(restored.gates) == 2

    ac = AccessController()
    ac.grant("alice", "editor")
    assert ac.can_read("alice") is True
    assert ac.can_write("alice") is True
    tok_kp = DilithiumSignatures(44).generate_keypair()
    token = ac.sign_access_token("alice", tok_kp)
    assert ac.verify_access_token(token, tok_kp.public_key) is True

    payload_kp = SPHINCSSignatures(128).generate_keypair()
    sig_b64 = sign_payload(b"payload", payload_kp.secret_key)
    assert verify_signature(b"payload", sig_b64, payload_kp.public_key) is True


def test_abir_guard_pqc_and_telemetry(monkeypatch):
    """AbirGuard delegates to FIPS 203/204/205, fails permissions closed, and telemetry uses AES-GCM."""
    from abirqu.internet import QKDTelemetryChannel

    k = Kyber768()
    kkp = k.keygen()
    ct, ss1 = k.encapsulate(kkp.public_key)
    assert k.decapsulate(ct, kkp.private_key) == ss1

    d = Dilithium2()
    dkp = d.keygen()
    dsig = d.sign(b"msg", dkp.private_key)
    assert d.verify(b"msg", dsig, dkp.public_key) is True

    s = Sphincs128f()
    skp = s.keygen()
    ssig = s.sign(b"msg", skp.private_key)
    assert s.verify(b"msg", ssig, skp.public_key) is True

    bqc = BlindQuantumComputing()
    with pytest.raises(NotImplementedError):
        bqc.obfuscate_circuit(Circuit(1))
    with pytest.raises(NotImplementedError):
        bqc.decrypt_results({"0": 10}, "00")

    guard = AbirGuard()
    assert guard.check_permissions("user", "read") is False
    guard.grant_permission("user", "read")
    assert guard.check_permissions("user", "read") is True

    fw_sig = guard.sign(b"firmware-v1", skp.private_key, algorithm="sphincs")
    assert guard.verify_quantum_firmware(b"firmware-v1", fw_sig, skp.public_key)["verified"] is True

    for algo in ("kyber", "dilithium", "sphincs"):
        res = guard.generate_keypair(algo)
        assert "public_key" in res and "private_key" in res
    with pytest.raises(NotImplementedError):
        guard.obfuscate_circuit(Circuit(1))

    qkd_sim = guard.simulate_qkd(num_bits=128)
    assert qkd_sim["simulation_only"] is True

    chan = QKDTelemetryChannel("probe-1", 500)
    neg = chan.negotiate_key(256)
    assert neg["simulation_only"] is True and "final_key_hex" not in neg
    frame = chan.encrypt_telemetry_frame("hello-telemetry")
    assert frame["simulation_only"] is True
    assert chan.decrypt_telemetry_frame(frame["ciphertext_hex"], frame["nonce_hex"]) == "hello-telemetry"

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
        assert suite.key_exchange()["shared_secret_match"] is True
        assert suite.qkd(bits=64)["simulation_only"] is True

        env = phase29.SignedExecutionEnvelope()
        sig = env.sign(b"payload")
        assert env.verify(b"payload", sig) is True


def test_gui_pqc_handlers_backed_by_fips_and_keychain():
    kg = handle_pqc_keygen({"scheme": "ml-kem-768"})
    assert kg["algorithm"] == "ML-KEM-768"
    assert kg["public_key_bytes"] == 1184
    assert "secret_key_hex" not in kg

    enc = handle_circuit_encrypt({
        "circuit_data": {
            "num_qubits": 2,
            "gates": [{"name": "H", "qubits": [0]}, {"name": "CX", "qubits": [0, 1]}],
        }
    })
    assert enc["algorithm"] == "ML-KEM-768+AES-256-GCM"
    assert enc["key"] == ""
    assert enc["key_id"].startswith("circuit_mlkem_")

    dec = handle_circuit_decrypt({
        "ciphertext": enc["ciphertext"],
        "encapsulation": enc["encapsulation"],
        "nonce": enc["nonce"],
        "algorithm": enc["algorithm"],
        "key_id": enc["key_id"],
    })
    assert dec["success"] is True and dec["num_qubits"] == 2 and dec["num_gates"] == 2


def test_satellite_qkd_handler_realistic_zenith_and_noise_bound():
    from abirqu.quantum_communication import SatelliteLink, SatelliteLinkBudgetPlanner

    direct_res = SatelliteLinkBudgetPlanner(link=SatelliteLink(altitude_km=500, elevation_deg=90)).simulate(10**9)
    assert direct_res.simulation_only is True
    assert direct_res.unvalidated_against_mission is True
    assert direct_res.planning_estimate_only is True

    resp = handle_qcomm_satellite({"altitude_km": 500, "elevation_deg": 90, "num_pulses": 1e9})
    assert "secure" not in resp
    assert resp["simulation_only"] is True
    assert resp["unvalidated_against_mission"] is True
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
