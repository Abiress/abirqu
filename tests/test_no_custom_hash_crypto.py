"""Task C7: CI static check failing if any file in abirqu/ defines a custom KEM, signature, or cipher from hash functions."""

import ast
from pathlib import Path
from typing import List

import pytest

ROOT = Path(__file__).resolve().parent.parent

_CRYPTO_OP_KEYWORDS = (
    "kem",
    "encap",
    "decap",
    "sign",
    "verify",
    "encrypt",
    "decrypt",
    "cipher",
    "keygen",
    "key_exchange",
    "key_stream",
    "obfuscate",
)

# Legitimate non-primitive uses (Grover SHA-256 quantum oracle synthesis, deterministic cache/job IDs)
_ALLOWLISTED_PATHS = {
    "abirqu/crypto/__init__.py",
    "abirqu/job_orchestration.py",
    "abirqu/plugin_market.py",
}


def scan_source_for_custom_hash_crypto(source: str, rel_path: str) -> List[str]:
    """Return violations where ``hashlib`` or bitwise XOR stream logic implements KEM/sig/cipher ops."""
    if rel_path in _ALLOWLISTED_PATHS:
        return []

    tree = ast.parse(source, filename=rel_path)
    violations: List[str] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_lower = node.name.lower()
            is_crypto_fn = any(kw in fn_lower for kw in _CRYPTO_OP_KEYWORDS)
            uses_hashlib = False
            uses_xor_cipher = False
            for child in ast.walk(node):
                if isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name) and child.value.id == "hashlib":
                    uses_hashlib = True
                if isinstance(child, ast.Name) and child.id in ("key_stream", "keystream"):
                    uses_xor_cipher = True
                if isinstance(child, ast.BitXor) and ("encrypt" in fn_lower or "decrypt" in fn_lower or "obfuscate" in fn_lower):
                    uses_xor_cipher = True
            if is_crypto_fn and uses_hashlib:
                violations.append(f"{rel_path}:{node.lineno} function '{node.name}' uses hashlib inside crypto primitive")
            if uses_xor_cipher:
                violations.append(f"{rel_path}:{node.lineno} function '{node.name}' defines XOR/keystream cipher")
    return violations


def test_repo_has_no_custom_hash_based_kem_signature_or_cipher():
    pkg_dir = ROOT / "abirqu"
    all_violations: List[str] = []
    for py_file in sorted(pkg_dir.rglob("*.py")):
        rel = py_file.relative_to(ROOT).as_posix()
        # Local gitignored historical scratch directory (`abirqu/phases/`) is not part of the repo tree
        if rel.startswith("abirqu/phases/"):
            continue
        src = py_file.read_text(encoding="utf-8", errors="ignore")
        all_violations.extend(scan_source_for_custom_hash_crypto(src, rel))
    assert not all_violations, f"Custom hash-based cryptography detected: {all_violations}"


@pytest.mark.parametrize(
    "bad_code",
    [
        "import hashlib\ndef encrypt_frame(k, pt):\n    return hashlib.sha256(k).digest()\n",
        "import hashlib\ndef encapsulate(pk):\n    return hashlib.sha3_256(pk).digest()\n",
        "import hashlib\ndef sign_token(msg, sk):\n    return hashlib.sha256(sk + msg).hexdigest()\n",
        "def decrypt_blob(ct, k):\n    return bytes(a ^ b for a, b in zip(ct, k))\n",
    ],
)
def test_static_scanner_catches_injected_custom_hash_crypto(bad_code):
    hits = scan_source_for_custom_hash_crypto(bad_code, "abirqu/evil_custom_crypto.py")
    assert hits, "Static check failed to detect injected custom hash-based crypto"
