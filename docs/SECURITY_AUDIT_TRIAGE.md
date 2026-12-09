# Security Scanner Triage Log

Last reviewed: 2026-12-09 (branch `ide-v2`).

| Scanner | Scope | Observed Result | Triage Decision / Notes |
|---|---|---|---|
| `npm audit --omit=dev --audit-level=high` | `gui/package-lock.json` | 0 vulnerabilities | Enforced in `.github/workflows/ci.yml` (`security-scans`) |
| `cargo audit` | `Cargo.lock`, `gui/src-tauri/Cargo.lock` | 0 CVEs; 4 transitive unmaintained notices (`gtk`/`objc2` upstream Tauri deps) | Monitor upstream `tauri` 2.x updates; no exploitable advisory |
| `pip-audit` | Installed `abirqu` runtime deps | CI enforced | Fails CI on unpatched Python dependency CVEs |
| `bandit -r abirqu -ll` | `abirqu/` Python source | 0 High, 0 un-triaged Medium after fixing `compression.py`, `sparse.py`, `quantum_os/queue.py` & scheme-checking `copilot/__init__.py` | `SandboxedNamespace.execute` (`plugin_market.py` `# nosec B102`) retained only for legacy compatibility; IDE uses `OutOfProcessPluginHost` |
| `semgrep` | `abirqu/`, `gui/src/` | CI enforced (`--severity ERROR`) | Catches injection, unsafe deserialization, and XSS patterns |
| Secret Scanning (`gitleaks` CLI) | Git working tree & commits | CI enforced (`gitleaks detect --no-git` / commit scan) | Blocks accidental API tokens, private keys, and `.env` commits |
