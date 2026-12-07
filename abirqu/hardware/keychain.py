"""
OS Keychain Credential Store for AbirQu Hardware Providers.

Stores API tokens/keys exclusively in the OS keychain (macOS Keychain,
Windows Credential Locker, Linux SecretService / KWallet) when an unlocked
native backend is available, or in ephemeral process memory otherwise.
Plaintext credential files on disk are explicitly forbidden, and logged or
returned secrets are always masked.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from typing import Dict, Optional

logger = logging.getLogger(__name__)

SERVICE_NAME = "com.abirqu.studio.providers"


def mask_secret(secret: Optional[str]) -> str:
    """Mask a secret token, preserving at most the last 4 characters."""
    if not secret:
        return ""
    if len(secret) <= 4:
        return "*" * len(secret)
    return ("*" * max(4, len(secret) - 4)) + secret[-4:]


class KeychainCredentialStore:
    """Secure OS keychain wrapper with plaintext-file rejection."""

    def __init__(self, service_name: str = SERVICE_NAME):
        self.service_name = service_name
        self._memory_vault: Dict[str, str] = {}
        self._backend_name = self._detect_backend()

    def _detect_backend(self) -> str:
        try:
            import keyring
            kr = keyring.get_keyring()
            cls_name = f"{type(kr).__module__}.{type(kr).__name__}".lower()
            # Explicitly reject fail/null/plaintext-file backends
            if "plaintext" in cls_name or "fail.keyring" in cls_name or "null" in cls_name:
                return "memory_ephemeral"
            if "chainer" in cls_name:
                # ChainerBackend wraps sub-backends; inspect viable backends
                viable = [
                    b for b in getattr(kr, "backends", [])
                    if "plaintext" not in type(b).__name__.lower()
                    and "fail" not in type(b).__name__.lower()
                    and "null" not in type(b).__name__.lower()
                ]
                if not viable:
                    return "memory_ephemeral"
            return "os_keychain"
        except Exception:
            if sys.platform == "darwin" and shutil.which("security"):
                return "os_keychain_cli"
            return "memory_ephemeral"

    @property
    def storage_backend(self) -> str:
        return self._backend_name

    def set_secret(self, provider: str, secret: str) -> str:
        """Store secret for provider in OS keychain or ephemeral memory; return backend used."""
        key = provider.lower().strip()
        if not secret:
            raise ValueError("Credential secret cannot be empty")

        if self._backend_name == "os_keychain":
            try:
                import keyring
                keyring.set_password(self.service_name, key, secret)
                self._memory_vault.pop(key, None)
                logger.info("Stored credential for %s in OS keychain (%s)", key, mask_secret(secret))
                return "os_keychain"
            except Exception:
                # Headless / no SecretService daemon unlocked: fall back to memory only
                self._backend_name = "memory_ephemeral"

        if self._backend_name == "os_keychain_cli" and sys.platform == "darwin":
            try:
                subprocess.run(
                    ["security", "add-generic-password", "-U", "-s", self.service_name, "-a", key, "-w", secret],
                    check=True,
                    capture_output=True,
                )
                logger.info("Stored credential for %s in macOS Keychain (%s)", key, mask_secret(secret))
                return "os_keychain"
            except Exception:
                self._backend_name = "memory_ephemeral"

        self._memory_vault[key] = secret
        logger.info("Stored credential for %s in ephemeral session vault (%s)", key, mask_secret(secret))
        return "memory_ephemeral"

    def get_secret(self, provider: str) -> Optional[str]:
        """Retrieve secret for provider without logging it."""
        key = provider.lower().strip()
        if key in self._memory_vault:
            return self._memory_vault[key]

        if self._backend_name == "os_keychain":
            try:
                import keyring
                val = keyring.get_password(self.service_name, key)
                if val:
                    return val
            except Exception:
                pass

        if self._backend_name == "os_keychain_cli" and sys.platform == "darwin":
            try:
                res = subprocess.run(
                    ["security", "find-generic-password", "-s", self.service_name, "-a", key, "-w"],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                val = res.stdout.strip()
                if val:
                    return val
            except Exception:
                pass

        return None

    def get_masked_secret(self, provider: str) -> str:
        """Return safely masked credential preview."""
        return mask_secret(self.get_secret(provider))

    def has_secret(self, provider: str) -> bool:
        return bool(self.get_secret(provider))

    def delete_secret(self, provider: str) -> bool:
        """Remove credential for provider from OS keychain and session memory."""
        key = provider.lower().strip()
        removed = key in self._memory_vault
        self._memory_vault.pop(key, None)

        if self._backend_name == "os_keychain":
            try:
                import keyring
                keyring.delete_password(self.service_name, key)
                removed = True
            except Exception:
                pass

        if self._backend_name == "os_keychain_cli" and sys.platform == "darwin":
            try:
                subprocess.run(
                    ["security", "delete-generic-password", "-s", self.service_name, "-a", key],
                    check=True,
                    capture_output=True,
                )
                removed = True
            except Exception:
                pass

        return removed
