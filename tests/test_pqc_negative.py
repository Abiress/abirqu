"""Task C3: Negative cryptographic tests for FIPS 203/204/205 and authenticated circuits.

Covers wrong key, wrong message, wrong domain context, tampered ciphertext/nonce/AAD,
and truncated inputs across ML-KEM, ML-DSA, SLH-DSA, CircuitProtector,
AccessController, sign_payload/verify_signature, AbirGuard, and QKDTelemetryChannel.
"""

import pytest
from cryptography.exceptions import InvalidTag

from abirqu.circuit import Circuit
from abirqu.cloud.abir_guard import AbirGuard
from abirqu.internet import QKDTelemetryChannel
from abirqu.security import (
    MLDSA,
    MLKEM,
    SLHDSA,
    AccessController,
    CircuitProtector,
    sign_payload,
    verify_signature,
)


@pytest.mark.parametrize("level", [512, 768, 1024])
def test_ml_kem_negative_wrong_key_tampered_and_truncated(level):
    kem = MLKEM(level)
    kp1 = kem.generate_keypair()
    kp2 = kem.generate_keypair()

    enc = kem.encapsulate(kp1.public_key)

    # Wrong secret key -> implicit rejection yields different secret
    assert kem.decapsulate(enc.ciphertext, kp2.secret_key) != enc.shared_secret

    # Tampered ciphertext -> different secret
    tampered = bytes([enc.ciphertext[0] ^ 0x01]) + enc.ciphertext[1:]
    assert kem.decapsulate(tampered, kp1.secret_key) != enc.shared_secret

    # Truncated inputs raise ValueError cleanly
    with pytest.raises(ValueError):
        kem.encapsulate(kp1.public_key[:-1])
    with pytest.raises(ValueError):
        kem.decapsulate(enc.ciphertext[:-1], kp1.secret_key)
    with pytest.raises(ValueError):
        kem.decapsulate(enc.ciphertext, kp1.secret_key[:-1])


@pytest.mark.parametrize("level", [44, 65, 87])
def test_ml_dsa_negative_wrong_key_wrong_msg_tampered_and_truncated(level):
    dsa = MLDSA(level)
    kp1 = dsa.generate_keypair()
    kp2 = dsa.generate_keypair()
    msg = b"circuit-authorization-payload"
    sig = dsa.sign(msg, kp1.secret_key, context=b"ctx-a")

    # Wrong public key MUST fail
    assert dsa.verify(msg, sig, kp2.public_key, context=b"ctx-a") is False
    # Wrong message MUST fail
    assert dsa.verify(b"tampered-payload", sig, kp1.public_key, context=b"ctx-a") is False
    # Wrong domain context MUST fail
    assert dsa.verify(msg, sig, kp1.public_key, context=b"ctx-b") is False
    assert dsa.verify(msg, sig, kp1.public_key) is False
    # Tampered signature byte MUST fail
    tampered_sig = bytes([sig.signature[-1] ^ 0x80]) if len(sig.signature) == 1 else (sig.signature[:-1] + bytes([sig.signature[-1] ^ 0x80]))
    assert dsa.verify(msg, tampered_sig, kp1.public_key, context=b"ctx-a") is False
    # Truncated signature or public key MUST fail
    assert dsa.verify(msg, sig.signature[:-1], kp1.public_key, context=b"ctx-a") is False
    assert dsa.verify(msg, sig, kp1.public_key[:-1], context=b"ctx-a") is False
    # Truncated secret key MUST raise ValueError
    with pytest.raises(ValueError):
        dsa.sign(msg, kp1.secret_key[:-1])


@pytest.mark.parametrize("level", [128, 192, 256])
def test_slh_dsa_negative_wrong_key_wrong_msg_tampered_and_truncated(level):
    slh = SLHDSA(level)
    kp1 = slh.generate_keypair()
    kp2 = slh.generate_keypair()
    msg = b"firmware-manifest-v1"
    sig = slh.sign(msg, kp1.secret_key)

    # Wrong public key MUST fail
    assert slh.verify(msg, sig, kp2.public_key) is False
    # Wrong message MUST fail
    assert slh.verify(msg + b"!", sig, kp1.public_key) is False
    # Tampered signature MUST fail
    tampered_sig = bytes([sig.signature[0] ^ 0x01]) + sig.signature[1:]
    assert slh.verify(msg, tampered_sig, kp1.public_key) is False
    # Truncated inputs
    assert slh.verify(msg, sig.signature[:64], kp1.public_key) is False
    assert slh.verify(msg, sig, kp1.public_key[:-1]) is False
    with pytest.raises(ValueError):
        slh.sign(msg, kp1.secret_key[:-1])


def test_circuit_protector_and_access_control_negative():
    protector = CircuitProtector(768)
    kp1 = protector.generate_keys()
    kp2 = MLKEM(768).generate_keypair()

    circ = Circuit(2, "neg_test")
    circ.h(0)
    circ.cx(0, 1)
    bundle = protector.encrypt_circuit(circ, kp1.public_key)

    # Wrong recipient key -> AES-GCM InvalidTag because KEM yields wrong SS
    with pytest.raises(InvalidTag):
        protector.decrypt_circuit(bundle, kp2.secret_key)

    # Tampered ciphertext -> InvalidTag
    bad_ct = dict(bundle, ciphertext=bytes([bundle["ciphertext"][0] ^ 0xFF]) + bundle["ciphertext"][1:])
    with pytest.raises(InvalidTag):
        protector.decrypt_circuit(bad_ct, kp1.secret_key)

    # Tampered encapsulation -> InvalidTag
    bad_enc = dict(bundle, encapsulation=bytes([bundle["encapsulation"][0] ^ 0x01]) + bundle["encapsulation"][1:])
    with pytest.raises(InvalidTag):
        protector.decrypt_circuit(bad_enc, kp1.secret_key)

    # Tampered nonce or truncated ciphertext -> InvalidTag
    bad_nonce = dict(bundle, nonce=bytes([bundle["nonce"][0] ^ 0x01]) + bundle["nonce"][1:])
    with pytest.raises(InvalidTag):
        protector.decrypt_circuit(bad_nonce, kp1.secret_key)
    with pytest.raises(InvalidTag):
        protector.decrypt_circuit(dict(bundle, ciphertext=bundle["ciphertext"][:-4]), kp1.secret_key)

    # AccessController + top-level sign_payload/verify_signature negative checks
    ac = AccessController()
    ac.grant("alice", "editor")
    dk1 = MLDSA(44).generate_keypair()
    dk2 = MLDSA(44).generate_keypair()
    tok = ac.sign_access_token("alice", dk1)
    assert ac.verify_access_token(tok, dk2.public_key) is False
    assert ac.verify_access_token(tok[:-5], dk1.public_key) is False

    skp1 = SLHDSA(128).generate_keypair()
    skp2 = SLHDSA(128).generate_keypair()
    sig_b64 = sign_payload(b"good", skp1.secret_key)
    assert verify_signature(b"bad", sig_b64, skp1.public_key) is False
    assert verify_signature(b"good", sig_b64, skp2.public_key) is False
    assert verify_signature(b"good", "not-valid-b64!!", skp1.public_key) is False

    # AbirGuard & telemetry negative checks
    guard = AbirGuard()
    assert guard.check_permissions("bob", "admin") is False
    assert guard.verify(b"m", b"short", skp1.public_key, algorithm="sphincs") is False

    chan = QKDTelemetryChannel("probe", 500)
    frame = chan.encrypt_telemetry_frame("telemetry")
    bad_hex = f"{(int(frame['ciphertext_hex'][:2], 16) ^ 1):02x}" + frame["ciphertext_hex"][2:]
    with pytest.raises(InvalidTag):
        chan.decrypt_telemetry_frame(bad_hex, frame["nonce_hex"])
