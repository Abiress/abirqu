"""DISABLED post-quantum security stubs.

All toy PQC implementations in this module (KyberKEM, DilithiumSignatures,
SPHINCSSignatures, CircuitProtector, AccessController token signing,
sign_payload, and verify_signature) are DISABLED because they were non-standard
and cryptographically insecure stubs (for example, recoverable shared secrets
and signatures verified without binding to the public key).

For production post-quantum cryptography, use a vetted implementation of:
  - NIST FIPS 203 (ML-KEM / Kyber)
  - NIST FIPS 204 (ML-DSA / Dilithium)
  - NIST FIPS 205 (SLH-DSA / SPHINCS+)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .circuit import Circuit

_PQC_DISABLED_MSG = (
    "Disabled for security: abirqu.security toy PQC stubs are non-standard and "
    "insecure. Use a vetted library implementing NIST FIPS 203 (ML-KEM), "
    "FIPS 204 (ML-DSA), or FIPS 205 (SLH-DSA)."
)


@dataclass
class EncryptedCircuit:
    ciphertext: str
    nonce: str
    digest: str
    algorithm: str = "xor-sha256-demo"


@dataclass
class KyberKeyPair:
    public_key: bytes
    secret_key: bytes
    security_level: int = 768


@dataclass
class KyberCiphertext:
    ciphertext: bytes
    shared_secret: bytes


@dataclass
class DilithiumKeyPair:
    public_key: bytes
    secret_key: bytes
    security_level: int = 2


@dataclass
class DilithiumSignature:
    signature: bytes


@dataclass
class SPHINCSKeyPair:
    public_key: bytes
    secret_key: bytes
    security_level: int = 128


@dataclass
class SPHINCSSignature:
    signature: bytes


class KyberKEM:
    """DISABLED toy CRYSTALS-Kyber stub.

    All operations raise NotImplementedError because this non-standard stub was
    cryptographically insecure (shared secret recoverable from public inputs).
    Use a vetted NIST FIPS 203 (ML-KEM) implementation instead.
    """

    PARAMS = {
        512: {"n": 256, "k": 2, "q": 3329, "eta1": 3, "eta2": 2, "du": 10, "dv": 4},
        768: {"n": 256, "k": 3, "q": 3329, "eta1": 2, "eta2": 2, "du": 10, "dv": 4},
        1024: {"n": 256, "k": 4, "q": 3329, "eta1": 2, "eta2": 2, "du": 11, "dv": 5},
    }

    def __init__(self, security_level: int = 768) -> None:
        if security_level not in self.PARAMS:
            raise ValueError(f"Invalid security level: {security_level}. Use 512, 768, or 1024.")
        self.params = self.PARAMS[security_level]
        self.security_level = security_level

    def _sample_poly(self, seed: bytes, offset: int = 0) -> List[int]:
        """Disabled toy polynomial sampler."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _ntt(self, poly: List[int]) -> List[int]:
        """Disabled toy NTT transform."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _poly_mul(self, a: List[int], b: List[int]) -> List[int]:
        """Disabled toy polynomial multiplier."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def generate_keypair(self) -> KyberKeyPair:
        """Disabled: insecure toy Kyber stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def encapsulate(self, public_key: bytes) -> KyberCiphertext:
        """Disabled: shared secret was recoverable from public inputs."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def decapsulate(self, ciphertext: KyberCiphertext, secret_key: bytes) -> bytes:
        """Disabled: insecure toy Kyber stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


class DilithiumSignatures:
    """DISABLED toy CRYSTALS-Dilithium stub.

    All operations raise NotImplementedError because this non-standard stub was
    cryptographically insecure (verifier ignored public_key binding).
    Use a vetted NIST FIPS 204 (ML-DSA) implementation instead.
    """

    PARAMS = {
        2: {"n": 256, "k": 4, "l": 4, "q": 8380417, "eta": 2, "tau": 39, "gamma1": 2**17, "gamma2": (8380417 - 1)//32},
        3: {"n": 256, "k": 6, "l": 5, "q": 8380417, "eta": 4, "tau": 49, "gamma1": 2**19, "gamma2": (8380417 - 1)//32},
        5: {"n": 256, "k": 8, "l": 7, "q": 8380417, "eta": 2, "tau": 60, "gamma1": 2**19, "gamma2": (8380417 - 1)//32},
    }

    def __init__(self, security_level: int = 2) -> None:
        if security_level not in self.PARAMS:
            raise ValueError(f"Invalid security level: {security_level}. Use 2, 3, or 5.")
        self.params = self.PARAMS[security_level]
        self.security_level = security_level

    def _sample_poly(self, seed: bytes, offset: int = 0) -> List[int]:
        """Disabled toy polynomial sampler."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _high_bits(self, x: int) -> int:
        """Disabled toy helper."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _low_bits(self, x: int) -> int:
        """Disabled toy helper."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def generate_keypair(self) -> DilithiumKeyPair:
        """Disabled: insecure toy Dilithium stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def sign(self, message: bytes, secret_key: bytes) -> DilithiumSignature:
        """Disabled: insecure toy Dilithium stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify(self, message: bytes, signature: DilithiumSignature, public_key: bytes) -> bool:
        """Disabled: toy verifier ignored public_key binding."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


class SPHINCSSignatures:
    """DISABLED toy SPHINCS+ stub.

    All operations raise NotImplementedError because this non-standard stub was
    disabled for security. Use a vetted NIST FIPS 205 (SLH-DSA) implementation instead.
    """

    PARAMS = {
        128: {"n": 16, "h": 66, "d": 12, "w": 16, "k": 14, "a": 12, "log_a": 7},
        192: {"n": 24, "h": 66, "d": 12, "w": 16, "k": 14, "a": 12, "log_a": 7},
        256: {"n": 32, "h": 66, "d": 12, "w": 16, "k": 14, "a": 12, "log_a": 7},
    }

    def __init__(self, security_level: int = 128) -> None:
        if security_level not in self.PARAMS:
            raise ValueError(f"Invalid security level: {security_level}. Use 128, 192, or 256.")
        self.params = self.PARAMS[security_level]
        self.security_level = security_level

    def _hash(self, data: bytes, salt: bytes = b"") -> bytes:
        """Disabled toy hash helper."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _wots_keygen(self, seed: bytes) -> Tuple[List[bytes], List[bytes]]:
        """Disabled toy WOTS+ key generation."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _wots_sign(self, message: bytes, sk: List[bytes]) -> List[bytes]:
        """Disabled toy WOTS+ signing."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def _wots_verify(self, message: bytes, sig: List[bytes], pk: List[bytes]) -> bool:
        """Disabled toy WOTS+ verification."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def generate_keypair(self) -> SPHINCSKeyPair:
        """Disabled: insecure non-standard SPHINCS+ stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def sign(self, message: bytes, secret_key: bytes) -> SPHINCSSignature:
        """Disabled: insecure non-standard SPHINCS+ stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify(self, message: bytes, signature: SPHINCSSignature, public_key: bytes) -> bool:
        """Disabled: insecure non-standard SPHINCS+ stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


class CircuitProtector:
    """Disabled circuit protection wrapper (depended on insecure KyberKEM stub)."""

    def __init__(self, security_level: int = 768) -> None:
        self.security_level = security_level
        self.key_pair: Optional[KyberKeyPair] = None

    def generate_keys(self) -> KyberKeyPair:
        """Disabled: insecure toy PQC stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def encrypt_circuit(self, circuit: Circuit, recipient_public_key: bytes) -> Dict[str, bytes]:
        """Disabled: depended on insecure KyberKEM stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def decrypt_circuit(self, encrypted: Dict[str, bytes], secret_key: bytes) -> Circuit:
        """Disabled: depended on insecure KyberKEM stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


class AccessController:
    """Role-based access control state; cryptographic token signing is disabled."""

    def __init__(self) -> None:
        self._roles: Dict[str, str] = {}

    def grant(self, subject: str, role: str) -> None:
        self._roles[subject] = role

    def can_read(self, subject: str) -> bool:
        return self._roles.get(subject) in {"reader", "editor", "owner"}

    def can_write(self, subject: str) -> bool:
        return self._roles.get(subject) in {"editor", "owner"}

    def sign_access_token(self, subject: str, key_pair: DilithiumKeyPair) -> bytes:
        """Disabled: depended on insecure DilithiumSignatures stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)

    def verify_access_token(self, token: bytes, public_key: bytes) -> bool:
        """Disabled: depended on insecure DilithiumSignatures stub."""
        raise NotImplementedError(_PQC_DISABLED_MSG)


def sign_payload(payload: bytes, key: bytes) -> str:
    """Disabled: toy SPHINCS+ wrapper exposed raw key material."""
    raise NotImplementedError(_PQC_DISABLED_MSG)


def verify_signature(payload: bytes, signature_b64: str, key: bytes) -> bool:
    """Disabled: toy SPHINCS+ wrapper."""
    raise NotImplementedError(_PQC_DISABLED_MSG)
