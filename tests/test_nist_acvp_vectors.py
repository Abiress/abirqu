"""Task C2: Official NIST ACVP known-answer & verification tests for FIPS 203/204/205.

Vectors sourced verbatim from https://github.com/usnistgov/ACVP-Server
(``ML-KEM-encapDecap-FIPS203``, ``ML-DSA-sigVer-FIPS204``, ``SLH-DSA-sigVer-FIPS205``).
"""

import json
from pathlib import Path

import pytest

from abirqu.security import MLDSA, MLKEM, SLHDSA

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "nist_acvp_vectors.json"
_VECTORS = json.loads(_FIXTURE.read_text(encoding="utf-8"))

_KEM_LEVELS = {"ML-KEM-512": 512, "ML-KEM-768": 768, "ML-KEM-1024": 1024}
_DSA_LEVELS = {"ML-DSA-44": 44, "ML-DSA-65": 65, "ML-DSA-87": 87}
_SLH_LEVELS = {
    "SLH-DSA-SHA2-128f": 128,
    "SLH-DSA-SHA2-192f": 192,
    "SLH-DSA-SHA2-256f": 256,
}


@pytest.mark.parametrize("vec", _VECTORS["ml_kem_decap"], ids=lambda v: v["parameterSet"])
def test_nist_acvp_ml_kem_decapsulation_and_corruption(vec):
    kem = MLKEM(_KEM_LEVELS[vec["parameterSet"]])
    dk = bytes.fromhex(vec["dk"])
    c = bytes.fromhex(vec["c"])
    expected_k = bytes.fromhex(vec["k"])

    assert kem.decapsulate(c, dk) == expected_k

    # Corrupt ciphertext -> implicit rejection yields different key
    corrupted_c = bytes([c[0] ^ 0xFF]) + c[1:]
    assert kem.decapsulate(corrupted_c, dk) != expected_k


@pytest.mark.parametrize(
    "vec",
    _VECTORS["ml_dsa_sigver"],
    ids=lambda v: f"{v['parameterSet']}-{'pass' if v['testPassed'] else 'fail'}-tc{v['tcId']}",
)
def test_nist_acvp_ml_dsa_sigver_and_corruption(vec):
    dsa = MLDSA(_DSA_LEVELS[vec["parameterSet"]])
    pk = bytes.fromhex(vec["pk"])
    msg = bytes.fromhex(vec["message"])
    ctx = bytes.fromhex(vec.get("context", ""))
    sig = bytes.fromhex(vec["signature"])

    got = dsa.verify(msg, sig, pk, context=ctx)
    assert got is vec["testPassed"]

    if vec["testPassed"]:
        corrupted_sig = bytes([sig[0] ^ 0x01]) + sig[1:]
        assert dsa.verify(msg, corrupted_sig, pk, context=ctx) is False
        assert dsa.verify(msg + b"\x00", sig, pk, context=ctx) is False


@pytest.mark.parametrize(
    "vec",
    _VECTORS["slh_dsa_sigver"],
    ids=lambda v: f"{v['parameterSet']}-{'pass' if v['testPassed'] else 'fail'}-tc{v['tcId']}",
)
def test_nist_acvp_slh_dsa_sigver_and_corruption(vec):
    slh = SLHDSA(_SLH_LEVELS[vec["parameterSet"]])
    pk = bytes.fromhex(vec["pk"])
    msg = bytes.fromhex(vec["message"])
    ctx = bytes.fromhex(vec.get("context", ""))
    sig = bytes.fromhex(vec["signature"])

    got = slh.verify(msg, sig, pk, context=ctx)
    assert got is vec["testPassed"]

    if vec["testPassed"]:
        corrupted_sig = bytes([sig[0] ^ 0x01]) + sig[1:]
        assert slh.verify(msg, corrupted_sig, pk, context=ctx) is False
        assert slh.verify(msg + b"\x00", sig, pk, context=ctx) is False
