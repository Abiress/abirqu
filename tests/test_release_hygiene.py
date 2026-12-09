"""Release hygiene checks (Task A3): legal owner, email, and license consistency."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_a3_consistent_owner_and_copyright():
    owner = "Abir Maheshwari"
    company = "Artificial Quantum Dyson Intelligence Pvt Ltd"

    license_txt = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "AbirQu Team" not in license_txt
    assert owner in license_txt
    assert company in license_txt

    pyproject_txt = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert owner in pyproject_txt
    assert "abhirsxn@gmail.com" in pyproject_txt

    setup_txt = (ROOT / "setup.py").read_text(encoding="utf-8")
    assert owner in setup_txt
    assert 'license="MIT"' in setup_txt

    root_cargo = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    assert owner in root_cargo
    assert 'license = "MIT"' in root_cargo

    pkg = json.loads((ROOT / "gui" / "package.json").read_text(encoding="utf-8"))
    assert owner in pkg["author"]
    assert company in pkg["author"]
    assert pkg["license"] == "MIT"

    tauri_cargo = (ROOT / "gui" / "src-tauri" / "Cargo.toml").read_text(encoding="utf-8")
    assert owner in tauri_cargo
    assert 'license = "MIT"' in tauri_cargo

    tauri_conf = json.loads((ROOT / "gui" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    assert tauri_conf["bundle"]["publisher"] == company
    assert owner in tauri_conf["bundle"]["copyright"]
    assert company in tauri_conf["bundle"]["copyright"]

    sec = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    docs_sec = (ROOT / "docs" / "SECURITY.md").read_text(encoding="utf-8")
    assert owner in sec and company in sec
    assert owner in docs_sec and company in docs_sec


def test_a4_version_consistency_across_all_manifests():
    import abirqu
    expected = abirqu.__version__
    assert expected == "1.3.0"
    assert f'version = "{expected}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version="{expected}"' in (ROOT / "setup.py").read_text(encoding="utf-8")
    assert f'version = "{expected}"' in (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    assert json.loads((ROOT / "gui" / "package.json").read_text(encoding="utf-8"))["version"] == expected
    assert json.loads((ROOT / "gui" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))["version"] == expected
    assert f'version = "{expected}"' in (ROOT / "gui" / "src-tauri" / "Cargo.toml").read_text(encoding="utf-8")
    assert f"[{expected}]" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
