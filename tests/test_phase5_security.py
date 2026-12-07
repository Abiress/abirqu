"""Phase 5 Security Gate Tests: Tauri CSP lock-down, updater disabled, and workspace jail checks."""
import json
import os


def test_tauri_csp_locked_down_and_no_updater():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    conf_path = os.path.join(repo_root, "gui", "src-tauri", "tauri.conf.json")
    with open(conf_path, "r", encoding="utf-8") as fh:
        conf = json.load(fh)

    csp = conf["app"]["security"]["csp"]
    assert isinstance(csp, str) and csp, "CSP must be locked down (non-null)"
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "http://" not in csp.replace("http://ipc.localhost", "")
    assert "https://" not in csp

    # Auto-updater must remain disabled until signing keys are configured
    assert "updater" not in conf.get("plugins", {})


def test_commands_rs_workspace_sandbox_present():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cmd_path = os.path.join(repo_root, "gui", "src-tauri", "src", "commands.rs")
    with open(cmd_path, "r", encoding="utf-8") as fh:
        src = fh.read()

    assert "fn resolve_in_workspace" in src
    assert "canonicalize" in src
    assert 's == ".."' in src
    assert "starts_with(&root)" in src
