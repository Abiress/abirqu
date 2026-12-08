"""
AbirGuard — Disabled Post-Quantum Security Stubs + Educational BB84 Simulation
===============================================================================
All toy cryptographic primitives in this module (`Kyber768`, `Dilithium2`,
`Sphincs128f`, `BlindQuantumComputing`, and their `AbirGuard` wrapper methods)
are DISABLED because they were non-standard and cryptographically insecure
stubs (for example, shared secrets derived directly from public key bytes and
signatures verified from public context without private-key proof).

For production post-quantum cryptography, use a vetted implementation of:
  - NIST FIPS 203 (ML-KEM)
  - NIST FIPS 204 (ML-DSA)
  - NIST FIPS 205 (SLH-DSA)

`BB84QKD` remains available strictly as a classical PRNG educational simulation.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

_PQC_DISABLED_MSG = (
    "Disabled for security: abirqu.cloud.abir_guard toy PQC stubs are "
    "non-standard and insecure. Use a vetted library implementing NIST FIPS 203 "
    "(ML-KEM), FIPS 204 (ML-DSA), or FIPS 205 (SLH-DSA)."
)

# --- Kyber-768 (ML-KEM) ---

@dataclass
class KyberKeyPair:
    """Kyber-768 key pair."""
    public_key: bytes
    private_key: bytes


class Kyber768:
    """Disabled toy Kyber-768 stub (shared secret was recoverable from public key)."""

    PK_SIZE = 1184
    SK_SIZE = 2400
    CT_SIZE = 1088
    SS_SIZE = 32

    def __init__(self, seed: Optional[bytes] = None):
        self._seed = seed

    def _derive_key(self, context: bytes) -> bytes:
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def keygen(self) -> KyberKeyPair:
        """Disabled: insecure toy Kyber-768 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def encapsulate(self, public_key: bytes) -> Tuple[bytes, bytes]:
        """Disabled: shared secret was computable from public_key and nonce."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def decapsulate(self, ciphertext: bytes, private_key: bytes) -> bytes:
        """Disabled: insecure toy Kyber-768 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    @staticmethod
    def _expand(seed: bytes, length: int) -> bytes:
        raise NotImplementedError(_PQC_DISABLED_MSG)

    @staticmethod
    def _derive(data: bytes, length: int) -> bytes:
        raise NotImplementedError(_PQC_DISABLED_MSG)


# --- Dilithium-2 (ML-DSA) ---

@dataclass
class DilithiumKeyPair:
    """Dilithium-2 key pair."""
    public_key: bytes
    private_key: bytes


class Dilithium2:
    """Disabled toy Dilithium-2 stub (embedded shared signing context in pk)."""

    PK_SIZE = 1312
    SK_SIZE = 2528
    SIG_SIZE = 2420

    def __init__(self, seed: Optional[bytes] = None):
        self._seed = seed

    def _derive(self, context: bytes, length: int) -> bytes:
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def keygen(self) -> DilithiumKeyPair:
        """Disabled: insecure toy Dilithium-2 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def sign(self, message: bytes, private_key: bytes) -> bytes:
        """Disabled: insecure toy Dilithium-2 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        """Disabled: insecure toy Dilithium-2 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


# --- SPHINCS+-128f ---

@dataclass
class SphincsKeyPair:
    """SPHINCS+ key pair."""
    public_key: bytes
    private_key: bytes


class Sphincs128f:
    """Disabled toy SPHINCS+-128f stub (signatures were forgeable from public_key)."""

    PK_SIZE = 32
    SK_SIZE = 64
    SIG_SIZE = 17088

    def __init__(self, seed: Optional[bytes] = None):
        self._seed = seed

    def keygen(self) -> SphincsKeyPair:
        """Disabled: insecure toy SPHINCS+ stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def sign(self, message: bytes, private_key: bytes) -> bytes:
        """Disabled: signatures were derived from public signing_ctx."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        """Disabled: insecure toy SPHINCS+ stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


# --- Quantum Circuit Obfuscation (BQC) ---

class BlindQuantumComputing:
    """Disabled repeating-key XOR circuit obfuscation stub."""

    def __init__(self, key: Optional[bytes] = None):
        self._key = key

    def obfuscate_circuit(self, circuit: Any) -> Tuple[str, str]:
        """Disabled: used repeating-key XOR without cryptographic security."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def decrypt_results(self, counts: Dict, key: str) -> Dict:
        """Disabled: no-op placeholder."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    @staticmethod
    def _xor(data: bytes, key: bytes) -> bytes:
        raise NotImplementedError(_PQC_DISABLED_MSG)


# --- BB84 QKD Simulation ---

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
        """Simulate BB84 key exchange.

        Parameters
        ----------
        num_bits : int
            Number of bits to exchange.
        eve_present : bool
            Whether Eve is intercepting.
        error_threshold : float
            QBER threshold for detecting Eve.

        Returns
        -------
        dict with shared_key, eve_detected, qber, bits_discarded
        """
        # Alice's bits and bases
        alice_bits = [os.urandom(1)[0] & 1 for _ in range(num_bits)]
        alice_bases = [os.urandom(1)[0] & 1 for _ in range(num_bits)]

        # Bob's bases
        bob_bases = [os.urandom(1)[0] & 1 for _ in range(num_bits)]

        # Eve's bases (if present)
        eve_bases = [os.urandom(1)[0] & 1 for _ in range(num_bits)] if eve_present else []

        # Transmission
        bob_bits = []
        for i in range(num_bits):
            bit = alice_bits[i]

            if eve_present:
                # Eve measures
                if eve_bases[i] != alice_bases[i]:
                    bit = os.urandom(1)[0] & 1  # Random collapse
                # Eve re-prepares
                if eve_bases[i] != bob_bases[i]:
                    bit = os.urandom(1)[0] & 1  # Random collapse
            else:
                if bob_bases[i] != alice_bases[i]:
                    bit = os.urandom(1)[0] & 1

            bob_bits.append(bit)

        # Sifting
        matching = [i for i in range(num_bits) if alice_bases[i] == bob_bases[i]]
        sifted_alice = [alice_bits[i] for i in matching]
        sifted_bob = [bob_bits[i] for i in matching]

        # Error estimation
        check_len = min(len(sifted_alice) // 2, 50)
        check_idx = list(range(check_len))
        errors = sum(1 for i in check_idx if sifted_alice[i] != sifted_bob[i])
        qber = errors / max(1, check_len)

        # Remaining key
        key_idx = list(range(check_len, len(sifted_alice)))
        shared_key = bytes(sifted_alice[i] * 128 + sifted_bob[i] for i in key_idx[:32])

        eve_detected = qber > error_threshold

        return {
            "shared_key": shared_key,
            "eve_detected": eve_detected,
            "qber": qber,
            "bits_discarded": num_bits - len(matching),
            "final_key_bits": len(key_idx),
            "simulation_only": True,
        }


# --- Main AbirGuard Interface ---

class AbirGuard:
    """AbirGuard interface (toy PQC primitives disabled; educational BB84 only).

    All key-generation, KEM, signature, firmware-verification, and BQC methods
    are disabled for security because the underlying stubs were non-standard
    and insecure. Use a vetted NIST FIPS 203/204/205 library instead.
    """

    def __init__(self, seed: Optional[bytes] = None):
        self._seed = seed
        self.kyber = Kyber768(seed[:32] if seed else None)
        self.dilithium = Dilithium2(seed[32:64] if seed and len(seed) >= 64 else seed)
        self.sphincs = Sphincs128f(seed[64:96] if seed and len(seed) >= 96 else seed)
        self.bqc = BlindQuantumComputing(seed[:32] if seed else None)
        self.qkd = BB84QKD()

    def check_permissions(self, *args, **kwargs) -> bool:
        """Disabled: placeholder always returned True without real authorization."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify_quantum_firmware(self, firmware_hex: str) -> Dict[str, Any]:
        """Disabled: previously claimed SPHINCS+-128f verification via plain SHA3-256."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def generate_keypair(self, algorithm: str = "kyber") -> Dict[str, Any]:
        """Disabled: insecure toy PQC stubs."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def encrypt_key_exchange(self, public_key: bytes) -> Tuple[bytes, bytes]:
        """Disabled: insecure toy Kyber-768 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def decrypt_key_exchange(self, ciphertext: bytes, private_key: bytes) -> bytes:
        """Disabled: insecure toy Kyber-768 stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def sign(self, message: bytes, private_key: bytes, algorithm: str = "dilithium") -> bytes:
        """Disabled: insecure toy signature stubs."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify(self, message: bytes, signature: bytes, public_key: bytes, algorithm: str = "dilithium") -> bool:
        """Disabled: insecure toy signature stubs."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def simulate_qkd(self, num_bits: int = 256, eve_present: bool = False) -> Dict:
        """Simulate BB84 QKD (educational simulation only; not cryptographic security)."""
        return self.qkd.simulate(num_bits=num_bits, eve_present=eve_present)

    def obfuscate_circuit(self, circuit: Any) -> Tuple[str, str]:
        """Disabled: weak repeating-key XOR obfuscation stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)
