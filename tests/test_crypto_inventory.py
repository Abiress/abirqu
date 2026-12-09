"""Task E1: Crypto inventory scanner tests across sample repository and CycloneDX BOM."""

import json

from abirqu.crypto.inventory import scan_cyclonedx_bom, scan_repository


def test_crypto_inventory_scanner_detects_all_planted_findings_no_false_negatives(tmp_path):
    # Plant RSA, ECC, DH, SHA-1, and a hard-coded private key
    (tmp_path / "app_crypto.py").write_text(
        "\n".join([
            "import hashlib",
            "from cryptography.hazmat.primitives.asymmetric import rsa, ec, dh",
            "digest = hashlib.sha1(b'legacy').hexdigest()",
            "rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)",
            "ec_key = ec.generate_private_key(ec.SECP256R1())",
            "dh_params = dh.generate_parameters(generator=2, key_size=2048)",
        ]),
        encoding="utf-8",
    )
    (tmp_path / "leaked.pem").write_text(
        "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIEpAIBAAKCAQEAtestonly\n-----END RSA PRIVATE KEY-----\n",
        encoding="utf-8",
    )
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "components": [
            {
                "type": "cryptographic-asset",
                "name": "TLS-KeyExchange-RSA-2048",
                "cryptoProperties": {"algorithmProperties": {"primitive": "pke", "parameterSetIdentifier": "2048"}},
            },
            {
                "type": "cryptographic-asset",
                "name": "Signing-ECDSA-P256",
                "cryptoProperties": {"algorithmProperties": {"primitive": "signature", "parameterSetIdentifier": "P-256"}},
            },
        ],
    }
    (tmp_path / "sbom.cdx.json").write_text(json.dumps(bom), encoding="utf-8")

    report = scan_repository(tmp_path)
    algs = {f.algorithm for f in report.findings}
    assert {"SHA-1", "RSA", "ECC", "Diffie-Hellman", "Hardcoded-Private-Key"}.issubset(algs)

    statuses = " ".join(f.nist_ir_8547_status for f in report.findings)
    assert "2030" in statuses and "2035" in statuses
    assert report.summary_by_priority["CRITICAL"] >= 2
    assert report.summary_by_priority["HIGH"] >= 3

    bom_hits = scan_cyclonedx_bom(tmp_path / "sbom.cdx.json")
    assert {f.algorithm for f in bom_hits} == {"RSA", "ECC"}
