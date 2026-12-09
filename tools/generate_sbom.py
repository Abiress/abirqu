"""Task F5: Generate CycloneDX 1.5 SBOM and validate third-party license compatibility."""

from __future__ import annotations

import importlib.metadata
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

INCOMPATIBLE_LICENSES = ("AGPL", "GPL-2.0-ONLY", "GPL-3.0-ONLY", "SSPL", "BSL-1.1")

_CORE_PY_DEPS = [
    "numpy",
    "scipy",
    "networkx",
    "requests",
    "packaging",
    "keyring",
    "cryptography",
    "pqcrypto",
]


def _spdx_short(meta: importlib.metadata.PackageMetadata) -> str:
    expr = meta.get("License-Expression")
    if expr:
        return expr.strip()
    classifiers = [c for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    if classifiers:
        return "; ".join(c.split("::")[-1].strip() for c in classifiers)
    lic = (meta.get("License") or "UNKNOWN").strip().splitlines()[0]
    return lic[:120] or "UNKNOWN"


def build_cyclonedx_sbom(repo_root: Path) -> Dict[str, Any]:
    components: List[Dict[str, Any]] = []

    # 1. Python runtime dependencies
    for name in _CORE_PY_DEPS:
        try:
            meta = importlib.metadata.metadata(name)
            version = meta.get("Version") or "unknown"
            lic = _spdx_short(meta)
        except importlib.metadata.PackageNotFoundError:
            version = "uninstalled"
            lic = "UNKNOWN"
        components.append({
            "type": "library",
            "name": name,
            "version": version,
            "purl": f"pkg:pypi/{name}@{version}",
            "licenses": [{"license": {"name": lic}}],
            "scope": "required",
        })

    # 2. Frontend npm direct dependencies from gui/package.json
    pkg_json = repo_root / "gui" / "package.json"
    if pkg_json.exists():
        pkg_data = json.loads(pkg_json.read_text(encoding="utf-8"))
        for dep, ver in sorted((pkg_data.get("dependencies") or {}).items()):
            components.append({
                "type": "library",
                "name": dep,
                "version": str(ver),
                "purl": f"pkg:npm/{dep}@{ver}",
                "scope": "required",
            })

    # 3. Direct Rust crates from gui/src-tauri/Cargo.toml
    cargo_toml = repo_root / "gui" / "src-tauri" / "Cargo.toml"
    if cargo_toml.exists():
        in_deps = False
        for line in cargo_toml.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                in_deps = stripped in ("[dependencies]", "[build-dependencies]")
                continue
            if in_deps and "=" in stripped and not stripped.startswith("#"):
                crate = stripped.split("=", 1)[0].strip()
                m = re.search(r'"([0-9][^"]*)"', stripped)
                ver = m.group(1) if m else "specified"
                components.append({
                    "type": "library",
                    "name": crate,
                    "version": ver,
                    "purl": f"pkg:cargo/{crate}@{ver}",
                    "scope": "required",
                })

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": {
                "type": "application",
                "name": "abirqu",
                "version": "1.3.0",
                "licenses": [{"license": {"id": "MIT"}}],
            },
        },
        "components": components,
    }


def check_license_compatibility(sbom: Dict[str, Any]) -> List[str]:
    issues: List[str] = []
    for comp in sbom.get("components", []):
        for lic_entry in comp.get("licenses", []):
            lic_obj = lic_entry.get("license", {})
            text = str(lic_obj.get("id") or lic_obj.get("name") or "").upper()
            for bad in INCOMPATIBLE_LICENSES:
                if bad in text:
                    issues.append(f"{comp.get('name')}: {text}")
    return issues


def main() -> int:
    import sys

    root = Path(__file__).resolve().parent.parent
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "sbom.cdx.json"
    sbom = build_cyclonedx_sbom(root)
    issues = check_license_compatibility(sbom)
    if issues:
        print("Incompatible licenses detected:", issues)
        return 1
    out_path.write_text(json.dumps(sbom, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({len(sbom['components'])} components)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
