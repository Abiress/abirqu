"""Task J4: Tests for offline Ed25519 license keys (valid, grace period, expired, tampered, wrong product)."""

import socket
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from abirqu.licensing import issue_license_key, verify_license_key


def test_offline_license_valid_grace_expired_tampered_and_wrong_product(monkeypatch):
    def _deny_net(*a, **kw):
        raise AssertionError("License verification must never phone home")

    monkeypatch.setattr(socket, "socket", _deny_net)

    priv = Ed25519PrivateKey.generate()
    pub_bytes = priv.public_key().public_bytes_raw()
    priv_bytes = priv.private_bytes_raw()

    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)

    # 1. Valid active key
    tok = issue_license_key(
        priv_bytes,
        licensee="IIT Quantum Lab",
        tier="education",
        expires_at=now + timedelta(days=30),
        grace_days=14,
        issued_at=now,
    )
    res_valid = verify_license_key(tok, pub_bytes, now=now)
    assert res_valid.valid is True and res_valid.status == "valid" and res_valid.in_grace_period is False
    assert res_valid.tier == "education"

    # 2. Grace period (5 days past expiry with 14-day grace)
    res_grace = verify_license_key(tok, pub_bytes, now=now + timedelta(days=35))
    assert res_grace.valid is True and res_grace.status == "grace_period" and res_grace.in_grace_period is True

    # 3. Expired beyond grace period (45 days > 30 + 14)
    res_exp = verify_license_key(tok, pub_bytes, now=now + timedelta(days=45))
    assert res_exp.valid is False and res_exp.status == "expired"

    # 4. Tampered payload or signature or wrong verification key
    header, payload_b64, sig_b64 = tok.split(".")
    tampered_payload = payload_b64[:-2] + ("AA" if not payload_b64.endswith("AA") else "BB")
    assert verify_license_key(f"{header}.{tampered_payload}.{sig_b64}", pub_bytes, now=now).status == "invalid_signature"
    other_pub = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    assert verify_license_key(tok, other_pub, now=now).status == "invalid_signature"
    assert verify_license_key("INVALID.TOKEN", pub_bytes, now=now).status == "malformed"

    # 5. Wrong product
    other_prod_tok = issue_license_key(
        priv_bytes,
        licensee="IIT Quantum Lab",
        tier="pro",
        product="other-product",
        expires_at=now + timedelta(days=30),
        issued_at=now,
    )
    res_wp = verify_license_key(other_prod_tok, pub_bytes, expected_product="abirqu-studio", now=now)
    assert res_wp.valid is False and res_wp.status == "wrong_product"
