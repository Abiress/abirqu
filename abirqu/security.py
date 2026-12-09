"""NIST Post-Quantum Cryptography wrappers backed by ``pqcrypto`` and ``cryptography``.

Implements standards-compliant FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), and
FIPS 205 (SLH-DSA) via the compiled ``pqcrypto==1.0.0`` library, combined with
HKDF-SHA256 + AES-256-GCM (via ``cryptography``) for circuit protection.

No custom cryptographic mathematics or hashlib-based KEM/signature primitives
are defined in this module.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple, Union

import pqcrypto
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pqcrypto.kem import ml_kem_512, ml_kem_768, ml_kem_1024
from pqcrypto.sign import (
    ml_dsa_44,
    ml_dsa_65,
    ml_dsa_87,
    slh_dsa_sha2_128f,
    slh_dsa_sha2_192f,
    slh_dsa_sha2_256f,
)

from .circuit import Circuit

_ML_KEM_MODULES = {
    512: ml_kem_512,
    768: ml_kem_768,
    1024: ml_kem_1024,
}

_ML_DSA_MODULES = {
    2: ml_dsa_44,
    44: ml_dsa_44,
    3: ml_dsa_65,
    65: ml_dsa_65,
    5: ml_dsa_87,
    87: ml_dsa_87,
}

_SLH_DSA_MODULES = {
    128: slh_dsa_sha2_128f,
    192: slh_dsa_sha2_192f,
    256: slh_dsa_sha2_256f,
}


def _zero_bytearray(buf: bytearray) -> None:
    """Best-effort overwrite of mutable key material buffer in RAM."""
    for i in range(len(buf)):
        buf[i] = 0


def _derive_aes256_key(shared_secret: bytes, info: bytes) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=info,
    ).derive(shared_secret)


@dataclass
class EncryptedCircuit:
    ciphertext: str
    nonce: str
    digest: str
    encapsulation: str = ""
    algorithm: str = "ML-KEM-768+AES-256-GCM"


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
    security_level: int = 44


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


MLKEMKeyPair = KyberKeyPair
MLKEMCiphertext = KyberCiphertext
MLDSAKeyPair = DilithiumKeyPair
MLDSASignature = DilithiumSignature
SLHDSAKeyPair = SPHINCSKeyPair
SLHDSASignature = SPHINCSSignature


class MLKEM:
    """NIST FIPS 203 ML-KEM wrapper backed by ``pqcrypto``."""

    SUPPORTED_LEVELS = (512, 768, 1024)

    def __init__(self, security_level: int = 768) -> None:
        if security_level not in _ML_KEM_MODULES:
            raise ValueError(f"Invalid ML-KEM security level: {security_level}. Use 512, 768, or 1024.")
        self.security_level = security_level
        self._impl = _ML_KEM_MODULES[security_level]
        self.algorithm_name = f"ML-KEM-{security_level}"

    def generate_keypair(self) -> KyberKeyPair:
        pk, sk = self._impl.keygen()
        return KyberKeyPair(
            public_key=bytes(pk),
            secret_key=bytes(sk),
            security_level=self.security_level,
        )

    def encapsulate(self, public_key: bytes) -> KyberCiphertext:
        if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != self._impl.PUBLIC_KEY_SIZE:
            raise ValueError(
                f"{self.algorithm_name} public key must be {self._impl.PUBLIC_KEY_SIZE} bytes"
            )
        ct, ss = self._impl.encaps(bytes(public_key))
        return KyberCiphertext(ciphertext=bytes(ct), shared_secret=bytes(ss))

    def decapsulate(self, ciphertext: Union[KyberCiphertext, bytes], secret_key: bytes) -> bytes:
        ct_bytes = ciphertext.ciphertext if isinstance(ciphertext, KyberCiphertext) else bytes(ciphertext)
        if len(ct_bytes) != self._impl.CIPHERTEXT_SIZE:
            raise ValueError(
                f"{self.algorithm_name} ciphertext must be {self._impl.CIPHERTEXT_SIZE} bytes"
            )
        if not isinstance(secret_key, (bytes, bytearray)) or len(secret_key) != self._impl.SECRET_KEY_SIZE:
            raise ValueError(
                f"{self.algorithm_name} secret key must be {self._impl.SECRET_KEY_SIZE} bytes"
            )
        return bytes(self._impl.decaps(bytes(secret_key), ct_bytes))


KyberKEM = MLKEM


class MLDSA:
    """NIST FIPS 204 ML-DSA wrapper backed by ``pqcrypto``."""

    _LEVEL_ALIASES = {2: 44, 44: 44, 3: 65, 65: 65, 5: 87, 87: 87}

    def __init__(self, security_level: int = 44) -> None:
        if security_level not in self._LEVEL_ALIASES:
            raise ValueError(f"Invalid ML-DSA parameter set: {security_level}. Use 44, 65, or 87 (or aliases 2, 3, 5).")
        self.security_level = self._LEVEL_ALIASES[security_level]
        self._impl = _ML_DSA_MODULES[self.security_level]
        self.algorithm_name = f"ML-DSA-{self.security_level}"

    def generate_keypair(self) -> DilithiumKeyPair:
        pk, sk = self._impl.keygen()
        return DilithiumKeyPair(
            public_key=bytes(pk),
            secret_key=bytes(sk),
            security_level=self.security_level,
        )

    def sign(self, message: bytes, secret_key: bytes, context: bytes = b"") -> DilithiumSignature:
        if not isinstance(secret_key, (bytes, bytearray)) or len(secret_key) != self._impl.SECRET_KEY_SIZE:
            raise ValueError(
                f"{self.algorithm_name} secret key must be {self._impl.SECRET_KEY_SIZE} bytes"
            )
        sig = self._impl.sign(bytes(secret_key), bytes(message), context=bytes(context) if context else None)
        return DilithiumSignature(signature=bytes(sig))

    def verify(
        self,
        message: bytes,
        signature: Union[DilithiumSignature, bytes],
        public_key: bytes,
        context: bytes = b"",
    ) -> bool:
        sig_bytes = signature.signature if isinstance(signature, DilithiumSignature) else bytes(signature)
        if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != self._impl.PUBLIC_KEY_SIZE:
            return False
        if len(sig_bytes) != self._impl.SIGNATURE_SIZE:
            return False
        try:
            self._impl.verify(
                bytes(public_key),
                bytes(message),
                sig_bytes,
                context=bytes(context) if context else None,
            )
            return True
        except (pqcrypto.InvalidSignatureError, ValueError):
            return False


DilithiumSignatures = MLDSA


class SLHDSA:
    """NIST FIPS 205 SLH-DSA-SHA2-{128f,192f,256f} wrapper backed by ``pqcrypto``."""

    def __init__(self, security_level: int = 128) -> None:
        if security_level not in _SLH_DSA_MODULES:
            raise ValueError(f"Invalid SLH-DSA parameter set: {security_level}. Use 128, 192, or 256.")
        self.security_level = security_level
        self._impl = _SLH_DSA_MODULES[security_level]
        self.algorithm_name = f"SLH-DSA-SHA2-{security_level}f"

    def generate_keypair(self) -> SPHINCSKeyPair:
        pk, sk = self._impl.keygen()
        return SPHINCSKeyPair(
            public_key=bytes(pk),
            secret_key=bytes(sk),
            security_level=self.security_level,
        )

    def sign(self, message: bytes, secret_key: bytes, context: bytes = b"") -> SPHINCSSignature:
        if not isinstance(secret_key, (bytes, bytearray)) or len(secret_key) != self._impl.SECRET_KEY_SIZE:
            raise ValueError(
                f"{self.algorithm_name} secret key must be {self._impl.SECRET_KEY_SIZE} bytes"
            )
        sig = self._impl.sign(bytes(secret_key), bytes(message), context=bytes(context) if context else None)
        return SPHINCSSignature(signature=bytes(sig))

    def verify(
        self,
        message: bytes,
        signature: Union[SPHINCSSignature, bytes],
        public_key: bytes,
        context: bytes = b"",
    ) -> bool:
        sig_bytes = signature.signature if isinstance(signature, SPHINCSSignature) else bytes(signature)
        if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != self._impl.PUBLIC_KEY_SIZE:
            return False
        if len(sig_bytes) != self._impl.SIGNATURE_SIZE:
            return False
        try:
            self._impl.verify(
                bytes(public_key),
                bytes(message),
                sig_bytes,
                context=bytes(context) if context else None,
            )
            return True
        except (pqcrypto.InvalidSignatureError, ValueError):
            return False


SPHINCSSignatures = SLHDSA


class CircuitProtector:
    """Authenticated circuit encryption using ML-KEM (FIPS 203) + HKDF-SHA256 + AES-256-GCM."""

    def __init__(self, security_level: int = 768) -> None:
        self.security_level = security_level
        self._kem = MLKEM(security_level)
        self.key_pair: Optional[KyberKeyPair] = None

    def generate_keys(self) -> KyberKeyPair:
        self.key_pair = self._kem.generate_keypair()
        return self.key_pair

    def encrypt_circuit(self, circuit: Circuit, recipient_public_key: bytes) -> Dict[str, Any]:
        payload = json.dumps(
            {"name": circuit.name, "num_qubits": circuit.num_qubits, "qasm": circuit.to_qasm()},
            sort_keys=True,
        ).encode("utf-8")
        encap = self._kem.encapsulate(recipient_public_key)
        aes_key = bytearray(_derive_aes256_key(encap.shared_secret, b"abirqu-circuit-v1"))
        nonce = os.urandom(12)
        alg = f"{self._kem.algorithm_name}+AES-256-GCM"
        aad = alg.encode("utf-8")
        try:
            ciphertext = AESGCM(bytes(aes_key)).encrypt(nonce, payload, aad)
        finally:
            _zero_bytearray(aes_key)
        return {
            "algorithm": alg,
            "encapsulation": encap.ciphertext,
            "nonce": nonce,
            "ciphertext": ciphertext,
        }

    def decrypt_circuit(self, encrypted: Dict[str, Any], secret_key: bytes) -> Circuit:
        from .converters_inbound import from_qasm

        encap_ct = encrypted["encapsulation"]
        if isinstance(encap_ct, str):
            encap_ct = bytes.fromhex(encap_ct)
        nonce = encrypted["nonce"]
        if isinstance(nonce, str):
            nonce = bytes.fromhex(nonce)
        ciphertext = encrypted["ciphertext"]
        if isinstance(ciphertext, str):
            ciphertext = bytes.fromhex(ciphertext)

        ss = bytearray(self._kem.decapsulate(encap_ct, secret_key))
        aes_key = bytearray(_derive_aes256_key(bytes(ss), b"abirqu-circuit-v1"))
        aad = encrypted.get("algorithm", f"{self._kem.algorithm_name}+AES-256-GCM").encode("utf-8")
        try:
            plaintext = AESGCM(bytes(aes_key)).decrypt(nonce, ciphertext, aad)
        finally:
            _zero_bytearray(ss)
            _zero_bytearray(aes_key)

        obj = json.loads(plaintext.decode("utf-8"))
        circ = from_qasm(obj["qasm"])
        circ.name = obj.get("name", circ.name)
        return circ


class AccessController:
    """Role-based access control state with FIPS 204 ML-DSA token signing."""

    def __init__(self) -> None:
        self._roles: Dict[str, str] = {}
        self._signer = MLDSA(44)

    def grant(self, subject: str, role: str) -> None:
        self._roles[subject] = role

    def can_read(self, subject: str) -> bool:
        return self._roles.get(subject) in {"reader", "editor", "owner"}

    def can_write(self, subject: str) -> bool:
        return self._roles.get(subject) in {"editor", "owner"}

    def sign_access_token(self, subject: str, key_pair: DilithiumKeyPair) -> bytes:
        role = self._roles.get(subject, "none")
        claim = json.dumps({"subject": subject, "role": role}, sort_keys=True, separators=(",", ":")).encode("utf-8")
        sig = self._signer.sign(claim, key_pair.secret_key, context=b"abirqu-rbac-token-v1")
        token_obj = {
            "claim_b64": base64.b64encode(claim).decode("ascii"),
            "sig_b64": base64.b64encode(sig.signature).decode("ascii"),
        }
        return json.dumps(token_obj, separators=(",", ":")).encode("utf-8")

    def verify_access_token(self, token: bytes, public_key: bytes) -> bool:
        try:
            obj = json.loads(token.decode("utf-8"))
            claim = base64.b64decode(obj["claim_b64"])
            sig = base64.b64decode(obj["sig_b64"])
            return self._signer.verify(claim, sig, public_key, context=b"abirqu-rbac-token-v1")
        except Exception:
            return False


def sign_payload(payload: bytes, secret_key: bytes) -> str:
    """Sign ``payload`` using SLH-DSA-SHA2-128f (FIPS 205) and return base64 signature."""
    sig = SLHDSA(128).sign(payload, secret_key, context=b"abirqu-payload-v1")
    return base64.b64encode(sig.signature).decode("ascii")


def verify_signature(payload: bytes, signature_b64: str, public_key: bytes) -> bool:
    """Verify a base64 SLH-DSA-SHA2-128f signature produced by :func:`sign_payload`."""
    try:
        sig_bytes = base64.b64decode(signature_b64, validate=True)
    except Exception:
        return False
    return SLHDSA(128).verify(payload, sig_bytes, public_key, context=b"abirqu-payload-v1")
