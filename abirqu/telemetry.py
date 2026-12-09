"""Task F3: Opt-in telemetry & crash reporting (strictly off by default).

Never transmits circuit contents, QASM code, private keys, API credentials,
or file paths. By default ``enabled=False`` so zero network traffic occurs.
"""

from __future__ import annotations

import os
import platform
import sys
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

ALLOWED_FIELDS = frozenset({
    "event",
    "sdk_version",
    "os_name",
    "python_version",
    "feature_category",
    "error_type",
})

FORBIDDEN_FIELDS = frozenset({
    "circuit",
    "qasm",
    "code",
    "key",
    "secret",
    "secret_key",
    "private_key",
    "token",
    "api_key",
    "password",
    "path",
    "filepath",
    "payload",
})


@dataclass
class TelemetryConfig:
    enabled: bool = False
    endpoint: Optional[str] = None


def sanitize_telemetry_event(
    event: str,
    sdk_version: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """Build a strictly allowlisted telemetry payload with zero secrets or circuit data."""
    payload: Dict[str, str] = {
        "event": str(event)[:64],
        "sdk_version": str(sdk_version)[:32],
        "os_name": platform.system(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
    }
    if metadata:
        for k, v in metadata.items():
            kl = str(k).lower()
            if kl in FORBIDDEN_FIELDS:
                continue
            if kl in ALLOWED_FIELDS:
                payload[kl] = str(v)[:128]
    return payload


class TelemetryClient:
    """Privacy-first opt-in telemetry client (disabled by default)."""

    def __init__(
        self,
        enabled: Optional[bool] = None,
        transport: Optional[Callable[[Dict[str, str]], None]] = None,
    ) -> None:
        if enabled is None:
            env_val = os.getenv("ABIRQU_TELEMETRY_OPT_IN", "").strip().lower()
            self.enabled = env_val in ("1", "true", "yes")
        else:
            self.enabled = bool(enabled)
        self._transport = transport

    def record_event(
        self,
        event: str,
        sdk_version: str = "1.3.0",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, str]]:
        """Record an anonymized event ONLY when explicitly opted in."""
        if not self.enabled:
            return None
        sanitized = sanitize_telemetry_event(event, sdk_version, metadata=metadata)
        if self._transport is not None:
            self._transport(sanitized)
        return sanitized

    def record_crash(
        self,
        exc: BaseException,
        sdk_version: str = "1.3.0",
        feature_category: str = "unknown",
    ) -> Optional[Dict[str, str]]:
        """Record only the exception class name & category (no tracebacks, paths, or variables)."""
        return self.record_event(
            event="crash",
            sdk_version=sdk_version,
            metadata={
                "feature_category": feature_category,
                "error_type": type(exc).__name__,
            },
        )
