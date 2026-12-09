"""
AbirGuard — Post-Quantum Cryptography (NIST FIPS 203/204/205) + Educational BB84 Simulation
===========================================================================================
Provides ``Kyber768`` (ML-KEM-768), ``Dilithium2`` (ML-DSA-44), ``Sphincs128f``
(SLH-DSA-SHA2-128f), and ``AbirGuard`` backed by ``pqcrypto==1.0.0`` via
``abirqu.security``.

``BlindQuantumComputing`` remains intentionally disabled because client-side
obfuscation cannot provide cryptographic MBQC blindness. ``BB84QKD`` remains a
classical PRNG educational simulation only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional, Set, Tuple

from ..security import MLDSA, MLKEM, SLHDSA, CircuitProtector

_BQC_DISABLED_MSG = (
    "BlindQuantumComputing is disabled: true universal blind quantum computing "
    "requires interactive single-qubit measurement protocols with a photonic QPU; "
    "use CircuitProtector (ML-KEM-768 + AES-256-GCM) for transport confidentiality."
)


@dataclass
class KyberKeyPair:
    """ML-KEM-768 (FIPS 203) key pair."""

    public_key: bytes
    private_key: bytes


class Kyber768:
    """NIST FIPS 203 ML-KEM-768 wrapper backed by ``pqcrypto``."""

    PK_SIZE = 1184
    SK_SIZE = 2400
    CT_SIZE = 1088
    SS_SIZE = 32

    def __init__(self) -> None:
        self._kem = MLKEM(768)

    def keygen(self) -> KyberKeyPair:
        kp = self._kem.generate_keypair()
        return KyberKeyPair(public_key=kp.public_key, private_key=kp.secret_key)

    def encapsulate(self, public_key: bytes) -> Tuple[bytes, bytes]:
        enc = self._kem.encapsulate(public_key)
        return enc.ciphertext, enc.shared_secret

    def decapsulate(self, ciphertext: bytes, private_key: bytes) -> bytes:
        return self._kem.decapsulate(ciphertext, private_key)


@dataclass
class DilithiumKeyPair:
    """ML-DSA-44 (FIPS 204) key pair."""

    public_key: bytes
    private_key: bytes


class Dilithium2:
    """NIST FIPS 204 ML-DSA-44 signature wrapper backed by ``pqcrypto``."""

    PK_SIZE = 1312
    SK_SIZE = 2560
    SIG_SIZE = 2420

    def __init__(self) -> None:
        self._dsa = MLDSA(44)

    def keygen(self) -> DilithiumKeyPair:
        kp = self._dsa.generate_keypair()
        return DilithiumKeyPair(public_key=kp.public_key, private_key=kp.secret_key)

    def sign(self, message: bytes, private_key: bytes) -> bytes:
        return self._dsa.sign(message, private_key).signature

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        return self._dsa.verify(message, signature, public_key)


@dataclass
class SphincsKeyPair:
    """SLH-DSA-SHA2-128f (FIPS 205) key pair."""

    public_key: bytes
    private_key: bytes


class Sphincs128f:
    """NIST FIPS 205 SLH-DSA-SHA2-128f signature wrapper backed by ``pqcrypto``."""

    PK_SIZE = 32
    SK_SIZE = 64
    SIG_SIZE = 17088

    def __init__(self) -> None:
        self._slh = SLHDSA(128)

    def keygen(self) -> SphincsKeyPair:
        kp = self._slh.generate_keypair()
        return SphincsKeyPair(public_key=kp.public_key, private_key=kp.secret_key)

    def sign(self, message: bytes, private_key: bytes) -> bytes:
        return self._slh.sign(message, private_key).signature

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        return self._slh.verify(message, signature, public_key)


class BlindQuantumComputing:
    """Disabled classical circuit obfuscation stub (cannot provide MBQC blindness)."""

    def obfuscate_circuit(self, circuit: Any) -> Tuple[str, str]:
        raise NotImplementedError(_BQC_DISABLED_MSG)

    def decrypt_results(self, counts: Dict, key: str) -> Dict:
        raise NotImplementedError(_BQC_DISABLED_MSG)


class BB84QKD:
    """BB84 Quantum Key Distribution simulation (Educational Only).

    Simulates the BB84 protocol steps using ``os.urandom`` / classical logic
    for learning purposes; NOT cryptographic key establishment.
    """

    def simulate(
        self,
        num_bits: int = 256,
        eve_present: bool = False,
        error_threshold: float = 0.11,
    ) -> Dict[str, Any]:
        alice_bits = [os.urandom(1)[0] & 1 for _ in range(num_bits)]
        alice_bases = [os.urandom(1)[0] & 1 for _ in range(num_bits)]
        bob_bases = [os.urandom(1)[0] & 1 for _ in range(num_bits)]
        eve_bases = [os.urandom(1)[0] & 1 for _ in range(num_bits)] if eve_present else []

        bob_bits = []
        for i in range(num_bits):
            bit = alice_bits[i]
            if eve_present:
                if eve_bases[i] != alice_bases[i]:
                    bit = os.urandom(1)[0] & 1
                if eve_bases[i] != bob_bases[i]:
                    bit = os.urandom(1)[0] & 1
            else:
                if bob_bases[i] != alice_bases[i]:
                    bit = os.urandom(1)[0] & 1
            bob_bits.append(bit)

        matching = [i for i in range(num_bits) if alice_bases[i] == bob_bases[i]]
        sifted_alice = [alice_bits[i] for i in matching]
        sifted_bob = [bob_bits[i] for i in matching]

        check_len = min(len(sifted_alice) // 2, 50)
        errors = sum(1 for i in range(check_len) if sifted_alice[i] != sifted_bob[i])
        qber = errors / max(1, check_len)
        key_idx = list(range(check_len, len(sifted_alice)))
        shared_key = bytes((sifted_alice[i] * 128 + sifted_bob[i]) for i in key_idx[:32])
        eve_detected = qber > error_threshold

        return {
            "shared_key": shared_key,
            "eve_detected": eve_detected,
            "qber": qber,
            "bits_discarded": num_bits - len(matching),
            "final_key_bits": len(key_idx),
            "simulation_only": True,
        }


class AbirGuard:
    """AbirGuard PQC security interface backed by NIST FIPS 203/204/205."""

    def __init__(self) -> None:
        self.kyber = Kyber768()
        self.dilithium = Dilithium2()
        self.sphincs = Sphincs128f()
        self.protector = CircuitProtector(768)
        self.bqc = BlindQuantumComputing()
        self.qkd = BB84QKD()
        self._permissions: Dict[str, Set[str]] = {}

    def grant_permission(self, subject: str, action: str) -> None:
        self._permissions.setdefault(subject, set()).add(action)

    def check_permissions(self, subject: str, action: str) -> bool:
        """Fail closed unless ``subject`` has been explicitly granted ``action``."""
        return action in self._permissions.get(subject, set())

    def verify_quantum_firmware(
        self,
        firmware_payload: bytes,
        signature: bytes,
        public_key: bytes,
    ) -> Dict[str, Any]:
        """Verify firmware authenticity via SLH-DSA-SHA2-128f (FIPS 205)."""
        verified = self.sphincs.verify(firmware_payload, signature, public_key)
        return {"verified": verified, "algorithm": "SLH-DSA-SHA2-128f"}

    def generate_keypair(self, algorithm: str = "kyber") -> Dict[str, Any]:
        algo = algorithm.lower()
        if algo in ("kyber", "kyber768", "ml-kem-768"):
            kp = self.kyber.keygen()
            return {"algorithm": "ML-KEM-768", "public_key": kp.public_key, "private_key": kp.private_key}
        if algo in ("dilithium", "dilithium2", "ml-dsa-44"):
            kp = self.dilithium.keygen()
            return {"algorithm": "ML-DSA-44", "public_key": kp.public_key, "private_key": kp.private_key}
        if algo in ("sphincs", "sphincs128f", "slh-dsa-sha2-128f"):
            kp = self.sphincs.keygen()
            return {"algorithm": "SLH-DSA-SHA2-128f", "public_key": kp.public_key, "private_key": kp.private_key}
        raise ValueError(f"Unsupported PQC algorithm: {algorithm}")

    def encrypt_key_exchange(self, public_key: bytes) -> Tuple[bytes, bytes]:
        return self.kyber.encapsulate(public_key)

    def decrypt_key_exchange(self, ciphertext: bytes, private_key: bytes) -> bytes:
        return self.kyber.decapsulate(ciphertext, private_key)

    def sign(self, message: bytes, private_key: bytes, algorithm: str = "dilithium") -> bytes:
        algo = algorithm.lower()
        if algo in ("dilithium", "dilithium2", "ml-dsa-44"):
            return self.dilithium.sign(message, private_key)
        if algo in ("sphincs", "sphincs128f", "slh-dsa-sha2-128f"):
            return self.sphincs.sign(message, private_key)
        raise ValueError(f"Unsupported signature algorithm: {algorithm}")

    def verify(
        self,
        message: bytes,
        signature: bytes,
        public_key: bytes,
        algorithm: str = "dilithium",
    ) -> bool:
        algo = algorithm.lower()
        if algo in ("dilithium", "dilithium2", "ml-dsa-44"):
            return self.dilithium.verify(message, signature, public_key)
        if algo in ("sphincs", "sphincs128f", "slh-dsa-sha2-128f"):
            return self.sphincs.verify(message, signature, public_key)
        return False

    def simulate_qkd(self, num_bits: int = 256, eve_present: bool = False) -> Dict[str, Any]:
        """Simulate BB84 QKD (educational simulation only; not cryptographic security)."""
        return self.qkd.simulate(num_bits=num_bits, eve_present=eve_present)

    def obfuscate_circuit(self, circuit: Any) -> Tuple[str, str]:
        """Disabled: use ``CircuitProtector`` (ML-KEM-768 + AES-256-GCM) instead."""
        return self.bqc.obfuscate_circuit(circuit)
