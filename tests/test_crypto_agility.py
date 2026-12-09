"""Task C4: Algorithm-agility and X25519 + ML-KEM hybrid key exchange tests."""

import pytest

from abirqu.crypto.agility import CryptoRegistry, default_crypto_registry


def _run_kem_exchange(registry: CryptoRegistry, alg_name: str) -> bytes:
    kem = registry.get_kem(alg_name)
    pk, sk = kem.generate_keypair()
    ct, ss_sender = kem.encapsulate(pk)
    ss_receiver = kem.decapsulate(ct, sk)
    assert ss_sender == ss_receiver and len(ss_sender) == 32
    return ss_sender


def test_hybrid_x25519_mlkem_key_exchange_roundtrip_and_negative():
    for alg in ("X25519+ML-KEM-768", "X25519+ML-KEM-1024"):
        kem = default_crypto_registry.get_kem(alg)
        pk1, sk1 = kem.generate_keypair()
        _, sk2 = kem.generate_keypair()
        ct, ss_sender = kem.encapsulate(pk1)
        assert kem.decapsulate(ct, sk1) == ss_sender

        # Wrong secret key or tampered ciphertext payload yields different derived secret
        assert kem.decapsulate(ct, sk2) != ss_sender
        bad_payload_ct = ct[:10] + bytes([ct[10] ^ 0x01]) + ct[11:]
        assert kem.decapsulate(bad_payload_ct, sk1) != ss_sender
        # Tampered framing header raises ValueError cleanly
        with pytest.raises(ValueError):
            kem.decapsulate(bytes([ct[0] ^ 0x01]) + ct[1:], sk1)

        with pytest.raises(ValueError):
            kem.decapsulate(ct[:2], sk1)


def test_algorithm_agility_swap_with_stub_kem_and_signature():
    registry = CryptoRegistry()

    class _StubKEM:
        name = "STUB-KEM"

        def generate_keypair(self):
            return b"stub-pk-1", b"stub-sk-1"

        def encapsulate(self, public_key):
            return b"stub-ct:" + public_key, b"S" * 32

        def decapsulate(self, ciphertext, secret_key):
            assert secret_key == b"stub-sk-1"
            return b"S" * 32

    class _StubSig:
        name = "STUB-SIG"

        def generate_keypair(self):
            return b"stub-pk", b"stub-sk"

        def sign(self, message, secret_key):
            return b"sig:" + message

        def verify(self, message, signature, public_key):
            return public_key == b"stub-pk" and signature == b"sig:" + message

    registry.register_kem("STUB-KEM", _StubKEM)
    registry.register_signature("STUB-SIG", _StubSig)

    # Same caller function works identically across ML-KEM, Hybrid X25519+ML-KEM, and Stub
    for alg in ("ML-KEM-768", "X25519+ML-KEM-768", "STUB-KEM"):
        secret = _run_kem_exchange(registry, alg)
        assert len(secret) == 32

    for sig_alg in ("ML-DSA-44", "SLH-DSA-SHA2-128f", "STUB-SIG"):
        signer = registry.get_signature(sig_alg)
        pk, sk = signer.generate_keypair()
        sig = signer.sign(b"agile-msg", sk)
        assert signer.verify(b"agile-msg", sig, pk) is True
        assert signer.verify(b"other-msg", sig, pk) is False
