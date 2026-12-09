# AbirQu Security Policy & Vulnerability Disclosure

Copyright 2026 Abir Maheshwari <abhirsxn@gmail.com>
Artificial Quantum Dyson Intelligence Pvt Ltd

## 1. Supported Versions

| Version | Security Updates | Notes |
|---|---|---|
| `1.3.x` | Supported | Active branch (`ide-v2` release candidate) |
| `<= 1.2.5` | Unsupported (EOL / Advisories) | **Do NOT use** legacy `1.2.5` PQC stubs in `abirqu.security` or `abirqu.cloud.abir_guard` |

## 2. Reporting a Vulnerability (Private Channels)

Please report security vulnerabilities privately via either channel:

- **Private GitHub Security Advisory (preferred):** https://github.com/Abiress/abirqu/security/advisories/new
- **Email:** `abhirsxn@gmail.com` (Subject: `[SECURITY] AbirQu Vulnerability Report`)

Do **not** open public GitHub issues or pull requests for undisclosed vulnerabilities.

### Coordinated Disclosure SLA
- **Acknowledgment:** within 48 hours
- **Triage & initial assessment:** within 7 days
- **Coordinated disclosure:** upon release of patched version and advisory

## 3. RFC 9116 Machine-Readable Contact

See [`.well-known/security.txt`](.well-known/security.txt).

## 4. Threat Model & Architecture

For details on workspace path traversal isolation, out-of-process plugin isolation, OS keychain credential storage, and FIPS 203/204/205 PQC integration, see [`docs/SECURITY.md`](docs/SECURITY.md).
