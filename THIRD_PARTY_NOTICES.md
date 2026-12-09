# Third-Party Notices & Open-Source Licenses

**AbirQu** is licensed under the MIT License (`LICENSE`).
Copyright (c) 2026 Abir Maheshwari, Artificial Quantum Dyson Intelligence Pvt Ltd.

The binary distributions and Python SDK rely on the following runtime third-party packages:

## Core Python Runtime Dependencies

| Package | License | Role |
|---|---|---|
| `numpy` | BSD-3-Clause / 0BSD / MIT / Zlib | Dense array and linear algebra engine |
| `scipy` | BSD-3-Clause (wheels bundle OpenBLAS BSD-3-Clause; libquadmath LGPL-2.1-or-later w/ GCC runtime exception) | Sparse/scientific algorithms |
| `networkx` | BSD-3-Clause | Coupling maps & graph routing |
| `requests` | Apache-2.0 | HTTPS provider client |
| `packaging` | Apache-2.0 OR BSD-2-Clause | Version parsing |
| `keyring` | MIT | OS keychain credential backend |
| `cryptography` | Apache-2.0 OR BSD-3-Clause | HKDF-SHA256, AES-256-GCM, X25519, Ed25519 |
| `pqcrypto` | Apache-2.0 | Compiled NIST FIPS 203/204/205 (`ML-KEM`, `ML-DSA`, `SLH-DSA`) |

## Desktop IDE Dependencies (Frontend & Rust Shell)

Direct runtime libraries declared in `gui/package.json` (`react`, `react-dom`, `three`, `@react-three/fiber`, `@react-three/drei`, `@monaco-editor/react`, `lucide-react`, `zustand`, `@tauri-apps/api`, `@tauri-apps/plugin-shell`) and `gui/src-tauri/Cargo.toml` (`tauri`, `serde`, `serde_json`, `reqwest`, `keyring`, etc.) are permissively licensed (MIT / Apache-2.0 / BSD).
