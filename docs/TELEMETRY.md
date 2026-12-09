# Telemetry & Crash Reporting Policy

Telemetry and crash reporting in AbirQu and AbirQu Studio IDE are **disabled by default (`enabled = False`)**. Zero network requests are emitted unless a user explicitly opts in.

## Allowed Telemetry Fields

Only the allowlisted fields below (`abirqu.telemetry.ALLOWED_FIELDS`) may be collected when opted in:

| Field | Example Value | Description |
|---|---|---|
| `event` | `"ide_launch"` / `"crash"` | High-level event name |
| `sdk_version` | `"1.3.0"` | Installed AbirQu package version |
| `os_name` | `"Linux"` / `"Windows"` / `"Darwin"` | Operating system family |
| `python_version` | `"3.12"` | Major.minor Python version |
| `feature_category` | `"simulator"` | Coarse UI/SDK subsystem |
| `error_type` | `"ValueError"` | Exception class name only (no stack frames or locals) |

## Prohibited Data (Never Collected)

Circuit definitions, OpenQASM code, simulation measurement counts/statevectors, private keys, API credentials, OS usernames, hostnames, and workspace file paths are strictly excluded and stripped by `sanitize_telemetry_event()`.
