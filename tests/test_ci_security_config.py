"""Task G2: Verify CI configures all required security & dependency scanners and triage file exists."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_ci_configures_all_security_scanners_and_triage_doc():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for tool in ("pip-audit", "bandit", "semgrep", "cargo audit", "npm audit", "gitleaks"):
        assert tool in ci, f"Missing '{tool}' in .github/workflows/ci.yml"

    triage = (ROOT / "docs" / "SECURITY_AUDIT_TRIAGE.md").read_text(encoding="utf-8")
    for tool in ("npm audit", "cargo audit", "pip-audit", "bandit", "semgrep", "gitleaks"):
        assert tool in triage
