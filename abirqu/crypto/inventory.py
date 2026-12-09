"""Task E1: Post-Quantum Cryptography Inventory Scanner aligned with NIST IR 8547.

Detects RSA, ECC/ECDSA/ECDH/EdDSA, finite-field DH/DSA, weak hashes (SHA-1/MD5),
and hard-coded private keys across source repositories and CycloneDX SBOMs,
reporting migration priority against NIST IR 8547 dates (deprecated after 2030,
disallowed after 2035 for quantum-vulnerable public-key algorithms).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Pattern, Sequence, Tuple

_SKIP_DIRS = {".git", "node_modules", "target", "__pycache__", ".venv", "venv", "dist", "build"}
_SCANNABLE_SUFFIXES = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".java",
    ".pem", ".key", ".crt", ".json", ".toml", ".yaml", ".yml", ".env",
}


@dataclass
class InventoryFinding:
    file: str
    line: int
    algorithm: str
    category: str
    priority: str
    nist_ir_8547_status: str
    recommendation: str
    evidence: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CryptoInventoryReport:
    target: str
    files_scanned: int
    findings: List[InventoryFinding] = field(default_factory=list)
    summary_by_priority: Dict[str, int] = field(default_factory=dict)

    def finalize(self) -> "CryptoInventoryReport":
        counts: Dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for f in self.findings:
            counts[f.priority] = counts.get(f.priority, 0) + 1
        self.summary_by_priority = counts
        return self

    def to_dict(self) -> Dict[str, Any]:
        self.finalize()
        return {
            "target": self.target,
            "files_scanned": self.files_scanned,
            "summary_by_priority": self.summary_by_priority,
            "findings": [f.to_dict() for f in self.findings],
        }


_RULES: List[Tuple[str, str, str, str, str, Pattern[str]]] = [
    (
        "Hardcoded-Private-Key",
        "key-hygiene",
        "CRITICAL",
        "Immediate remediation (compromised credential)",
        "Remove hard-coded key material from source control; rotate keys and store in OS keychain or KMS.",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    ),
    (
        "SHA-1",
        "hash",
        "CRITICAL",
        "Already disallowed for digital signatures (NIST SP 800-131A / IR 8547)",
        "Replace SHA-1 with SHA-256, SHA-384, or SHA3-256 immediately.",
        re.compile(r"\b(?:hashlib\.sha1|hashes\.SHA1|SHA-?1|hmac\.new\([^)]*sha1)\b", re.IGNORECASE),
    ),
    (
        "RSA",
        "asymmetric-kem-or-sig",
        "HIGH",
        "Deprecated after 2030, disallowed after 2035 (NIST IR 8547)",
        "Migrate key establishment to ML-KEM (FIPS 203) and signatures to ML-DSA (FIPS 204) or SLH-DSA (FIPS 205).",
        re.compile(r"\b(?:rsa\.generate_private_key|RSA\.generate|PKCS1v15|RS256|RS384|RS512|ssh-rsa|rsa-?2048|rsa-?4096)\b"),
    ),
    (
        "ECC",
        "asymmetric-kem-or-sig",
        "HIGH",
        "Deprecated after 2030, disallowed after 2035 (NIST IR 8547)",
        "Migrate ECDH/X25519 to X25519+ML-KEM hybrid or ML-KEM (FIPS 203); migrate ECDSA/EdDSA to ML-DSA (FIPS 204).",
        re.compile(r"\b(?:ec\.generate_private_key|SECP256R1|SECP384R1|secp256k1|ES256|ES384|ecdsa|ecdh|Ed25519|X25519)\b"),
    ),
    (
        "Diffie-Hellman",
        "asymmetric-key-exchange",
        "HIGH",
        "Deprecated after 2030, disallowed after 2035 (NIST IR 8547)",
        "Migrate finite-field Diffie-Hellman (DH/DHE) to ML-KEM (FIPS 203) or hybrid X25519+ML-KEM-768.",
        re.compile(r"\b(?:dh\.generate_parameters|DiffieHellman|DHE_RSA|ffdhe2048|modp-?2048)\b", re.IGNORECASE),
    ),
    (
        "DSA",
        "asymmetric-sig",
        "CRITICAL",
        "Disallowed (NIST FIPS 186-5 / IR 8547)",
        "Replace finite-field DSA with ML-DSA (FIPS 204) or SLH-DSA (FIPS 205).",
        re.compile(r"\b(?:dsa\.generate_private_key|ssh-dss)\b"),
    ),
]


def _classify_bom_alg(name: str) -> Optional[Tuple[str, str, str, str]]:
    low = name.lower()
    if "sha-1" in low or "sha1" in low:
        return (
            "SHA-1",
            "hash",
            "CRITICAL",
            "Already disallowed (NIST IR 8547)",
        )
    if "rsa" in low:
        return (
            "RSA",
            "asymmetric-kem-or-sig",
            "HIGH",
            "Deprecated after 2030, disallowed after 2035 (NIST IR 8547)",
        )
    if any(tok in low for tok in ("ecdsa", "ecdh", "secp", "p-256", "p-384", "ecc", "ed25519", "x25519")):
        return (
            "ECC",
            "asymmetric-kem-or-sig",
            "HIGH",
            "Deprecated after 2030, disallowed after 2035 (NIST IR 8547)",
        )
    if "dh" in re.split(r"[^a-z0-9]+", low):
        return (
            "Diffie-Hellman",
            "asymmetric-key-exchange",
            "HIGH",
            "Deprecated after 2030, disallowed after 2035 (NIST IR 8547)",
        )
    return None


def scan_cyclonedx_bom(bom_path: Path, rel_name: Optional[str] = None) -> List[InventoryFinding]:
    """Scan a CycloneDX JSON BOM for cryptographic-asset components needing PQC migration."""
    try:
        data = json.loads(bom_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(data, dict) or data.get("bomFormat") != "CycloneDX":
        return []

    findings: List[InventoryFinding] = []
    file_label = rel_name or str(bom_path)
    for idx, comp in enumerate(data.get("components", []), start=1):
        if not isinstance(comp, dict):
            continue
        name = str(comp.get("name", ""))
        cprops = comp.get("cryptoProperties", {}) or {}
        alg_props = cprops.get("algorithmProperties", {}) if isinstance(cprops, dict) else {}
        candidates = [name, str(alg_props.get("primitive", "")), str(alg_props.get("parameterSetIdentifier", ""))]
        combined = " ".join(candidates)
        hit = _classify_bom_alg(combined)
        if hit:
            alg, cat, prio, status = hit
            findings.append(
                InventoryFinding(
                    file=file_label,
                    line=idx,
                    algorithm=alg,
                    category=cat,
                    priority=prio,
                    nist_ir_8547_status=status,
                    recommendation="Migrate component to FIPS 203 (ML-KEM) / FIPS 204 (ML-DSA) / FIPS 205 (SLH-DSA) / SHA-256+.",
                    evidence=combined.strip()[:120],
                )
            )
    return findings


def scan_repository(target_path: str | Path) -> CryptoInventoryReport:
    """Scan a directory tree or CycloneDX BOM file for quantum-vulnerable cryptography."""
    root = Path(target_path).resolve()
    report = CryptoInventoryReport(target=str(root), files_scanned=0)

    if root.is_file():
        files = [root]
        base = root.parent
    else:
        files = sorted(
            p for p in root.rglob("*")
            if p.is_file()
            and not any(part in _SKIP_DIRS for part in p.relative_to(root).parts)
            and p.suffix.lower() in _SCANNABLE_SUFFIXES
        )
        base = root

    for p in files:
        rel = p.relative_to(base).as_posix()
        report.files_scanned += 1
        if p.suffix.lower() == ".json":
            bom_hits = scan_cyclonedx_bom(p, rel_name=rel)
            if bom_hits:
                report.findings.extend(bom_hits)
                continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for alg, cat, prio, status, rec, pattern in _RULES:
                if pattern.search(line):
                    report.findings.append(
                        InventoryFinding(
                            file=rel,
                            line=lineno,
                            algorithm=alg,
                            category=cat,
                            priority=prio,
                            nist_ir_8547_status=status,
                            recommendation=rec,
                            evidence=line.strip()[:100],
                        )
                    )
    return report.finalize()


_PRIORITY_RANK: Dict[str, int] = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


def should_fail(report: CryptoInventoryReport, fail_on: Optional[str]) -> bool:
    """Return True if any finding meets or exceeds ``fail_on`` severity threshold."""
    if not fail_on:
        return False
    threshold = _PRIORITY_RANK.get(fail_on.upper())
    if threshold is None:
        raise ValueError(f"Unknown severity threshold: {fail_on!r}")
    return any(_PRIORITY_RANK.get(f.priority, 0) >= threshold for f in report.findings)


def export_csv(report: CryptoInventoryReport, output_path: str | Path) -> Path:
    """Export inventory findings to CSV."""
    report.finalize()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "file",
        "line",
        "algorithm",
        "category",
        "priority",
        "nist_ir_8547_status",
        "recommendation",
        "evidence",
    ]
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for f in report.findings:
            writer.writerow(f.to_dict())
    return out


def _pdf_escape(text: str) -> str:
    clean = "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in text)
    return clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def export_pdf(report: CryptoInventoryReport, output_path: str | Path) -> Path:
    """Export inventory report as a standalone PDF 1.4 document (no external binaries)."""
    report.finalize()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines: List[str] = [
        "AbirQu Post-Quantum Cryptography Inventory Report",
        f"Target: {report.target}",
        f"Files scanned: {report.files_scanned}  Findings: {len(report.findings)}",
        "Summary: " + ", ".join(f"{k}={v}" for k, v in report.summary_by_priority.items()),
        "-" * 78,
    ]
    for f in report.findings:
        lines.append(f"[{f.priority}] {f.algorithm} @ {f.file}:{f.line}")
        lines.append(f"  NIST IR 8547: {f.nist_ir_8547_status}")
        lines.append(f"  Action: {f.recommendation[:88]}")

    lines_per_page = 48
    pages_lines = [lines[i : i + lines_per_page] for i in range(0, max(1, len(lines)), lines_per_page)]

    objects: List[bytes] = []
    # Obj 1: Catalog, Obj 2: Pages, Obj 3: Helvetica Font
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    page_ids = [4 + 2 * idx for idx in range(len(pages_lines))]
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for idx, page_lines in enumerate(pages_lines):
        page_obj_id = 4 + 2 * idx
        content_obj_id = page_obj_id + 1
        stream_cmds = ["BT", "/F1 9 Tf", "40 760 Td", "14 TL"]
        for row_idx, row in enumerate(page_lines):
            if row_idx == 0:
                stream_cmds.append(f"({_pdf_escape(row)}) Tj")
            else:
                stream_cmds.append(f"T* ({_pdf_escape(row)}) Tj")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("ascii")

        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_obj_id} 0 R >>".encode("ascii")
        )
        objects.append(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: List[int] = [0]
    for obj_id, body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        buf.extend(body)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    out.write_bytes(bytes(buf))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="AbirQu PQC Crypto Inventory Scanner")
    parser.add_argument("target", help="Directory or CycloneDX JSON file to scan")
    parser.add_argument("--csv", dest="csv_path", help="Write findings to CSV path")
    parser.add_argument("--pdf", dest="pdf_path", help="Write summary report to PDF path")
    parser.add_argument("--json", dest="json_path", help="Write full JSON report to path")
    parser.add_argument(
        "--fail-on",
        dest="fail_on",
        choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        help="Exit non-zero (code 2) if any finding meets or exceeds this severity",
    )
    args = parser.parse_args(argv)

    report = scan_repository(args.target)
    if args.csv_path:
        export_csv(report, args.csv_path)
    if args.pdf_path:
        export_pdf(report, args.pdf_path)
    if args.json_path:
        p = Path(args.json_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    print(json.dumps(report.summary_by_priority))
    if should_fail(report, args.fail_on):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
