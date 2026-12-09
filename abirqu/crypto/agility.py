"""Task C4: Algorithm-agile cryptography registry and X25519 + ML-KEM hybrid KEM."""

from __future__ import annotations

import struct
from typing import Callable, Dict, Protocol, Tuple

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from ..security import MLDSA, MLKEM, SLHDSA, _zero_bytearray


class KEMProvider(Protocol):
    """Unified Key Encapsulation Mechanism interface."""

    name: str

    def generate_keypair(self) -> Tuple[bytes, bytes]:
        """Return ``(public_key, secret_key)``."""

    def encapsulate(self, public_key: bytes) -> Tuple[bytes, bytes]:
        """Return ``(ciphertext, shared_secret)``."""

    def decapsulate(self, ciphertext: bytes, secret_key: bytes) -> bytes:
        """Recover ``shared_secret`` from ``ciphertext`` and ``secret_key``."""


class SignatureProvider(Protocol):
    """Unified Digital Signature interface."""

    name: str

    def generate_keypair(self) -> Tuple[bytes, bytes]:
        """Return ``(public_key, secret_key)``."""

    def sign(self, message: bytes, secret_key: bytes) -> bytes:
        """Return detached signature bytes."""

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        """Return ``True`` iff ``signature`` is valid for ``message`` and ``public_key``."""


class MLKEMProvider:
    """Algorithm-agile wrapper around NIST FIPS 203 ML-KEM."""

    def __init__(self, security_level: int = 768) -> None:
        self._kem = MLKEM(security_level)
        self.name = self._kem.algorithm_name

    def generate_keypair(self) -> Tuple[bytes, bytes]:
        kp = self._kem.generate_keypair()
        return kp.public_key, kp.secret_key

    def encapsulate(self, public_key: bytes) -> Tuple[bytes, bytes]:
        enc = self._kem.encapsulate(public_key)
        return enc.ciphertext, enc.shared_secret

    def decapsulate(self, ciphertext: bytes, secret_key: bytes) -> bytes:
        return self._kem.decapsulate(ciphertext, secret_key)


class X25519MLKEMHybridProvider:
    """Hybrid KEM combining classical X25519 ECDH + FIPS 203 ML-KEM via HKDF-SHA256."""

    def __init__(self, mlkem_level: int = 768) -> None:
        self._mlkem = MLKEM(mlkem_level)
        self.name = f"X25519+{self._mlkem.algorithm_name}"

    @staticmethod
    def _pack(first: bytes, second: bytes) -> bytes:
        return struct.pack(">I", len(first)) + first + second

    @staticmethod
    def _unpack(blob: bytes) -> Tuple[bytes, bytes]:
        if len(blob) < 4:
            raise ValueError("Truncated hybrid cryptographic blob")
        (first_len,) = struct.unpack(">I", blob[:4])
        if 4 + first_len > len(blob):
            raise ValueError("Malformed hybrid cryptographic framing")
        return blob[4 : 4 + first_len], blob[4 + first_len :]

    @staticmethod
    def _combine(x_ss: bytes, pq_ss: bytes, context: bytes, alg_label: str) -> bytes:
        ikm = bytearray(x_ss + pq_ss)
        try:
            return HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=None,
                info=f"abirqu-hybrid-{alg_label}".encode("utf-8") + context,
            ).derive(bytes(ikm))
        finally:
            _zero_bytearray(ikm)

    def generate_keypair(self) -> Tuple[bytes, bytes]:
        pq_kp = self._mlkem.generate_keypair()
        x_sk = X25519PrivateKey.generate()
        x_pk_bytes = x_sk.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        x_sk_bytes = bytearray(
            x_sk.private_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PrivateFormat.Raw,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        try:
            pk = self._pack(pq_kp.public_key, x_pk_bytes)
            sk = self._pack(pq_kp.secret_key, bytes(x_sk_bytes))
            return pk, sk
        finally:
            _zero_bytearray(x_sk_bytes)

    def encapsulate(self, public_key: bytes) -> Tuple[bytes, bytes]:
        pq_pk, x_pk_bytes = self._unpack(public_key)
        peer_x_pk = X25519PublicKey.from_public_bytes(x_pk_bytes)

        eph_sk = X25519PrivateKey.generate()
        eph_pk_bytes = eph_sk.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        x_ss = bytearray(eph_sk.exchange(peer_x_pk))
        pq_enc = self._mlkem.encapsulate(pq_pk)
        try:
            ct = self._pack(pq_enc.ciphertext, eph_pk_bytes)
            context = eph_pk_bytes + x_pk_bytes
            shared_secret = self._combine(bytes(x_ss), pq_enc.shared_secret, context, self.name)
            return ct, shared_secret
        finally:
            _zero_bytearray(x_ss)

    def decapsulate(self, ciphertext: bytes, secret_key: bytes) -> bytes:
        pq_ct, eph_pk_bytes = self._unpack(ciphertext)
        pq_sk, x_sk_bytes = self._unpack(secret_key)

        x_sk_buf = bytearray(x_sk_bytes)
        try:
            x_sk = X25519PrivateKey.from_private_bytes(bytes(x_sk_buf))
            x_pk_bytes = x_sk.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
            peer_eph_pk = X25519PublicKey.from_public_bytes(eph_pk_bytes)
            x_ss = bytearray(x_sk.exchange(peer_eph_pk))
            try:
                pq_ss = self._mlkem.decapsulate(pq_ct, pq_sk)
                context = eph_pk_bytes + x_pk_bytes
                return self._combine(bytes(x_ss), pq_ss, context, self.name)
            finally:
                _zero_bytearray(x_ss)
        finally:
            _zero_bytearray(x_sk_buf)


class MLDSAProvider:
    """Algorithm-agile wrapper around NIST FIPS 204 ML-DSA."""

    def __init__(self, security_level: int = 44) -> None:
        self._dsa = MLDSA(security_level)
        self.name = self._dsa.algorithm_name

    def generate_keypair(self) -> Tuple[bytes, bytes]:
        kp = self._dsa.generate_keypair()
        return kp.public_key, kp.secret_key

    def sign(self, message: bytes, secret_key: bytes) -> bytes:
        return self._dsa.sign(message, secret_key).signature

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        return self._dsa.verify(message, signature, public_key)


class SLHDSAProvider:
    """Algorithm-agile wrapper around NIST FIPS 205 SLH-DSA."""

    def __init__(self, security_level: int = 128) -> None:
        self._slh = SLHDSA(security_level)
        self.name = self._slh.algorithm_name

    def generate_keypair(self) -> Tuple[bytes, bytes]:
        kp = self._slh.generate_keypair()
        return kp.public_key, kp.secret_key

    def sign(self, message: bytes, secret_key: bytes) -> bytes:
        return self._slh.sign(message, secret_key).signature

    def verify(self, message: bytes, signature: bytes, public_key: bytes) -> bool:
        return self._slh.verify(message, signature, public_key)


class CryptoRegistry:
    """Registry enabling runtime algorithm agility across KEM and signature providers."""

    def __init__(self) -> None:
        self._kems: Dict[str, Callable[[], KEMProvider]] = {}
        self._sigs: Dict[str, Callable[[], SignatureProvider]] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        for lvl in (512, 768, 1024):
            self.register_kem(f"ML-KEM-{lvl}", lambda l=lvl: MLKEMProvider(l))
        for lvl in (768, 1024):
            self.register_kem(f"X25519+ML-KEM-{lvl}", lambda l=lvl: X25519MLKEMHybridProvider(l))
        for lvl in (44, 65, 87):
            self.register_signature(f"ML-DSA-{lvl}", lambda l=lvl: MLDSAProvider(l))
        for lvl in (128, 192, 256):
            self.register_signature(f"SLH-DSA-SHA2-{lvl}f", lambda l=lvl: SLHDSAProvider(l))

    def register_kem(self, name: str, factory: Callable[[], KEMProvider]) -> None:
        self._kems[name] = factory

    def get_kem(self, name: str) -> KEMProvider:
        if name not in self._kems:
            raise ValueError(f"Unknown KEM algorithm: {name}")
        return self._kems[name]()

    def register_signature(self, name: str, factory: Callable[[], SignatureProvider]) -> None:
        self._sigs[name] = factory

    def get_signature(self, name: str) -> SignatureProvider:
        if name not in self._sigs:
            raise ValueError(f"Unknown signature algorithm: {name}")
        return self._sigs[name]()

    def list_kems(self):
        return sorted(self._kems.keys())

    def list_signatures(self):
        return sorted(self._sigs.keys())


default_crypto_registry = CryptoRegistry()
