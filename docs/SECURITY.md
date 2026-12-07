# AbirQu Studio & Core Threat Model and Security Policy

**Author**: Abir Maheshwari <abhirsxn@gmail.com>  
**Organization**: Artificial Quantum Dyson Intelligence Pvt Ltd  

## 1. Overview
AbirQu and AbirQu Studio provide an integrated quantum development environment and SDK. Because users load foreign quantum circuits, run community plugins, and connect to remote quantum hardware providers, the architecture enforces strict isolation boundaries across all layers.

---

## 2. Threat Model & Boundaries

### 2.1 Untrusted Circuit & File Inputs
- **Threat**: Malicious circuit files (OpenQASM 2/3, JSON, Quirk URLs) attempting remote code execution or prototype pollution.
- **Mitigation**:
  - OpenQASM parsing is performed by deterministic grammar lexers without invoking `eval` or dynamic code generation.
  - JSON and Quirk loaders strictly parse typed ASTs and instantiate primitive quantum gates.
  - Python scripts opened in the Monaco editor are treated strictly as text; parsing to visual circuit representations is done via AST regex/token extraction rather than arbitrary code execution.

### 2.2 Workspace Directory Traversal
- **Threat**: Attackers crafting file paths (e.g. `../../etc/passwd` or `..\..\Windows\System32`) via Tauri RPC commands to read or overwrite arbitrary system files.
- **Mitigation**:
  - The Tauri backend validates all file system access through `resolve_in_workspace()`.
  - Both the workspace root and target path are resolved using canonical path resolution (`canonicalize`).
  - Access is denied if the resolved canonical target path does not strictly start with the canonical workspace root prefix.

### 2.3 Plugin Process Isolation (Trusted Plugins Only — Not a Security Sandbox)
- **Threat**: Buggy plugins crashing or hanging the IDE process, or untrusted plugin code attempting unauthorized filesystem/network access.
- **Boundary & Trust Model**:
  - Plugins run out-of-process using `OutOfProcessPluginHost` in a worker subprocess solely for **crash containment and a hard 5-second timeout per hook**.
  - Pure-Python monkeypatches (`builtins.open`, `socket.connect`) can be bypassed via stdlib modules (`io.open`, `os.open`, `ctypes`); therefore `OutOfProcessPluginHost` is **NOT a security sandbox** and refuses any plugin unless `PluginManifest.trusted=True` is explicitly acknowledged. Only install and run plugins from trusted sources.

### 2.4 Credential Protection & Hardware Jobs
- **Threat**: Hardware tokens (IBM Quantum, AWS Braket, Rigetti) leaking into source control, logs, or plain-text files.
- **Mitigation**:
  - Credentials must be stored in the OS Keychain / Secret Service API or passed via ephemeral environment variables.
  - All logging and error handlers scrub and mask tokens, showing at most the last 4 characters.
  - Submitting jobs to real or paid quantum hardware backends requires explicit user confirmation with estimated shot count and cost.

### 2.5 Local IPC Protocol
- **Threat**: Unauthorized local processes or cross-site requests tampering with the headless backend server.
- **Mitigation**:
  - Headless server runs over standard I/O (stdio) or binds strictly to `127.0.0.1` with a cryptographically random per-session bearer token.
  - CORS and Host header enforcement reject foreign origins.

### 2.6 Tauri Content Security Policy (CSP), No Remote Code & Updates
- **Threat**: XSS injection, remote script execution, or unverified auto-update payload delivery inside the desktop webview.
- **Mitigation**:
  - Tauri `tauri.conf.json` enforces a strict CSP (`default-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'`) permitting only local bundled assets and Tauri IPC (`ipc:` / `http://ipc.localhost`).
  - Zero remote code loading or CDN script execution is permitted.
  - Self-update (`tauri-plugin-updater`) is explicitly disabled until cryptographic release signing keys are provisioned for CI releases.

### 2.7 Opt-In NL2Q Assistant Privacy
- **Threat**: Unintended leakage of user circuits or code prompts to external LLM services.
- **Mitigation**:
  - The NL2Q assistant is strictly **off by default**, requires explicit user opt-in and a session-only user API key, never executes generated circuits automatically, and labels all outputs `"AI-generated, verify"`.

---

## 3. Dependency Audit Posture (v1.2.5)
- `gui` production NPM dependencies (`npm audit --omit=dev`): 0 vulnerabilities after lockfile remediation.
- `gui/src-tauri` Rust crates (`cargo audit`): 0 vulnerabilities across Tauri & runtime crates (`cookie`, `serde_json`, `url` upgraded cleanly).
- Python (`pip-audit`): Run in release gate checks against active virtual environment requirements.


