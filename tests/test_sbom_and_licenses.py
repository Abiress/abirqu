"""Task F5: Verify CycloneDX SBOM generation, THIRD_PARTY_NOTICES.md, and license compatibility."""

from pathlib import Path
from tools.generate_sbom import build_cyclonedx_sbom, check_license_compatibility

ROOT = Path(__file__).resolve().parent.parent


def test_cyclonedx_sbom_and_third_party_notices():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for pkg in ("numpy", "scipy", "cryptography", "pqcrypto", "tauri"):
        assert pkg in notices

    sbom = build_cyclonedx_sbom(ROOT)
    assert sbom["bomFormat"] == "CycloneDX"
    assert sbom["specVersion"] == "1.5"
    names = {c["name"] for c in sbom["components"]}
    assert {"numpy", "scipy", "cryptography", "pqcrypto", "react", "tauri"}.issubset(names)

    issues = check_license_compatibility(sbom)
    assert issues == [], f"Incompatible licenses: {issues}"
