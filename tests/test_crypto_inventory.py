"""Task E1/E2: Crypto inventory scanner, CSV/PDF export, and CI fail-on gate tests."""

import csv
import json
import subprocess
import sys

from abirqu.crypto.inventory import export_csv, export_pdf, scan_cyclonedx_bom, scan_repository, should_fail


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


def test_crypto_inventory_csv_pdf_and_ci_exit_gate(tmp_path):
    vuln_dir = tmp_path / "vuln"
    vuln_dir.mkdir()
    (vuln_dir / "legacy.py").write_text(
        "from cryptography.hazmat.primitives.asymmetric import rsa\nk = rsa.generate_private_key(65537, 2048)\n",
        encoding="utf-8",
    )

    clean_dir = tmp_path / "clean"
    clean_dir.mkdir()
    (clean_dir / "safe.py").write_text("from pqcrypto.kem import ml_kem_768\n", encoding="utf-8")

    report = scan_repository(vuln_dir)
    assert should_fail(report, "HIGH") is True
    assert should_fail(report, "CRITICAL") is False

    csv_out = export_csv(report, tmp_path / "report.csv")
    with csv_out.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 1
    assert rows[0]["algorithm"] == "RSA"
    assert rows[0]["priority"] == "HIGH"

    pdf_out = export_pdf(report, tmp_path / "report.pdf")
    pdf_bytes = pdf_out.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_bytes
    assert b"AbirQu Post-Quantum Cryptography Inventory Report" in pdf_bytes
    assert b"RSA @ legacy.py:2" in pdf_bytes

    fail_proc = subprocess.run(
        [
            sys.executable, "-m", "abirqu.crypto.inventory", str(vuln_dir),
            "--csv", str(tmp_path / "cli.csv"),
            "--pdf", str(tmp_path / "cli.pdf"),
            "--fail-on", "HIGH",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert fail_proc.returncode == 2
    assert (tmp_path / "cli.csv").exists()
    assert (tmp_path / "cli.pdf").exists()

    ok_proc = subprocess.run(
        [sys.executable, "-m", "abirqu.crypto.inventory", str(clean_dir), "--fail-on", "HIGH"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ok_proc.returncode == 0
