"""Task J4: Offline-verifiable Ed25519 license keys for paid tiers (no phone-home).

Token format: ``ABIRQU1.<base64url_payload>.<base64url_ed25519_sig>``.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

DEFAULT_PRODUCT_ID = "abirqu-studio"


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


@dataclass
class LicenseVerificationResult:
    valid: bool
    status: str
    in_grace_period: bool = False
    product: Optional[str] = None
    tier: Optional[str] = None
    licensee: Optional[str] = None
    expires_at: Optional[str] = None
    days_remaining: Optional[int] = None


def issue_license_key(
    private_key_bytes: bytes,
    *,
    licensee: str,
    tier: str = "pro",
    product: str = DEFAULT_PRODUCT_ID,
    expires_at: datetime,
    grace_days: int = 14,
    issued_at: Optional[datetime] = None,
) -> str:
    """Create an offline-verifiable Ed25519 signed license token."""
    now = issued_at or datetime.now(timezone.utc)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    payload_obj = {
        "product": product,
        "tier": tier,
        "licensee": licensee,
        "issued_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
        "grace_days": max(0, int(grace_days)),
    }
    payload_bytes = json.dumps(payload_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    priv = Ed25519PrivateKey.from_private_bytes(private_key_bytes)
    sig = priv.sign(payload_bytes)
    return f"ABIRQU1.{_b64u_encode(payload_bytes)}.{_b64u_encode(sig)}"


def verify_license_key(
    token: str,
    public_key_bytes: bytes,
    *,
    expected_product: str = DEFAULT_PRODUCT_ID,
    now: Optional[datetime] = None,
) -> LicenseVerificationResult:
    """Verify an Ed25519 signed license key completely offline."""
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != "ABIRQU1":
        return LicenseVerificationResult(valid=False, status="malformed")

    try:
        payload_bytes = _b64u_decode(parts[1])
        sig_bytes = _b64u_decode(parts[2])
        pub = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        pub.verify(sig_bytes, payload_bytes)
    except (InvalidSignature, ValueError):
        return LicenseVerificationResult(valid=False, status="invalid_signature")

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
        product = str(payload["product"])
        tier = str(payload["tier"])
        licensee = str(payload["licensee"])
        expires_at_str = str(payload["expires_at"])
        expires_dt = datetime.fromisoformat(expires_at_str.replace("Z", "+00:00"))
        if expires_dt.tzinfo is None:
            expires_dt = expires_dt.replace(tzinfo=timezone.utc)
        grace_days = max(0, int(payload.get("grace_days", 14)))
    except Exception:
        return LicenseVerificationResult(valid=False, status="malformed")

    if product != expected_product:
        return LicenseVerificationResult(
            valid=False,
            status="wrong_product",
            product=product,
            tier=tier,
            licensee=licensee,
            expires_at=expires_at_str,
        )

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)

    delta_days = int((expires_dt - current).total_seconds() // 86400)
    if current <= expires_dt:
        return LicenseVerificationResult(
            valid=True,
            status="valid",
            in_grace_period=False,
            product=product,
            tier=tier,
            licensee=licensee,
            expires_at=expires_at_str,
            days_remaining=max(0, delta_days),
        )

    grace_deadline = expires_dt + timedelta(days=grace_days)
    if current <= grace_deadline:
        return LicenseVerificationResult(
            valid=True,
            status="grace_period",
            in_grace_period=True,
            product=product,
            tier=tier,
            licensee=licensee,
            expires_at=expires_at_str,
            days_remaining=delta_days,
        )

    return LicenseVerificationResult(
        valid=False,
        status="expired",
        in_grace_period=False,
        product=product,
        tier=tier,
        licensee=licensee,
        expires_at=expires_at_str,
        days_remaining=delta_days,
    )
