"""Honesty audit tests (Task B1): block unsubstantiated marketing/security claims."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BANNED_CLAIM_PATTERNS = [
    ("post-quantum secure", re.compile(r"post[\s-]+quantum[\s-]+secure", re.IGNORECASE)),
    ("unbreakable", re.compile(r"\bunbreakable\b", re.IGNORECASE)),
    ("quantum-safe", re.compile(r"quantum[\s-]+safe", re.IGNORECASE)),
    ("military-grade", re.compile(r"military[\s-]+grade", re.IGNORECASE)),
    ("NIST-approved claim", re.compile(r"nist[\s-]+approved", re.IGNORECASE)),
    ("AI-powered claim", re.compile(r"\bai[\s-]+powered\b", re.IGNORECASE)),
    ("production-grade claim", re.compile(r"production[\s-]+grade", re.IGNORECASE)),
    ("beat competitor claim", re.compile(r"\bbeat\s+(?:qiskit|cirq|braket)\b", re.IGNORECASE)),
]


def find_banned_claims(text: str, label: str = "<input>") -> list[str]:
    """Return list of human-readable hits if any banned claim phrase appears in *text*."""
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for name, pattern in BANNED_CLAIM_PATTERNS:
            if pattern.search(line):
                hits.append(f"{label}:{lineno}: matches banned claim '{name}': {line.strip()}")
    return hits


def _iter_audited_files() -> list[Path]:
    files: list[Path] = []
    for rel in ("README.md", "CHANGELOG.md", "SECURITY.md", "Cargo.toml", "pyproject.toml", "setup.py"):
        p = ROOT / rel
        if p.exists():
            files.append(p)
    for folder in (ROOT / "docs", ROOT / "abirqu" / "docs"):
        if folder.exists():
            for ext in ("*.md", "*.rst"):
                files.extend(sorted(folder.rglob(ext)))
    gui_src = ROOT / "gui" / "src"
    if gui_src.exists():
        for ext in ("*.ts", "*.tsx"):
            for p in sorted(gui_src.rglob(ext)):
                if "src/test/" in p.as_posix():
                    continue
                files.append(p)
    return files


def test_b1_no_banned_claims_in_docs_or_ui():
    """Fail if README, docs, manifests, or GUI source contain banned claims."""
    all_hits: list[str] = []
    for path in _iter_audited_files():
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        all_hits.extend(find_banned_claims(text, rel))

    assert not all_hits, "Unsubstantiated claims found:\n" + "\n".join(all_hits)


def test_b1_scanner_rejects_injected_banned_phrases():
    """Prove the honesty scanner catches each banned claim category when present."""
    samples = [
        "Our SDK is post-quantum secure and unbreakable.",
        "Certified quantum-safe and military-grade encryption.",
        "Uses NIST-approved cryptography and AI-powered synthesis.",
        "A production-grade library built to beat Qiskit.",
    ]
    for sample in samples:
        hits = find_banned_claims(sample, "synthetic.md")
        assert len(hits) >= 2, f"Expected banned claim detection on: {sample!r}"
