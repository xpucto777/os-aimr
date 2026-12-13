"""Egress guard: enforces network egress policy for Aili (pure stdlib)."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

_DEFAULT_PORTS = {"http": 80, "https": 443}


class EgressBlockedError(PermissionError):
    pass


def _origin(url: str) -> tuple[str, int]:
    """Return the canonical (scheme, port) origin for an http/https URL."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise EgressBlockedError(f"scheme {parsed.scheme!r} not allowed; only http/https")
    host = (parsed.hostname or "").lower()
    if not host:
        raise EgressBlockedError("URL has no host")
    port = parsed.port if parsed.port is not None else _DEFAULT_PORTS[scheme]
    return scheme, host, port


def _is_private_or_loopback(host: str) -> bool:
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False  # hostname, not an IP literal
    return addr.is_private or addr.is_loopback


class EgressGuard:
    """Validates outbound URLs against a configured egress mode."""

    def __init__(self, mode: str = "offline", allowed_endpoints: list[str] | None = None):
        self.mode = mode
        self.allowed_endpoints = set(allowed_endpoints or [])

    def validate_url(self, url: str) -> tuple[str, int]:
        """Validate a URL; return (host, port) or raise EgressBlockedError."""
        scheme, host, port = _origin(url)

        if self.mode == "offline":
            raise EgressBlockedError("egress mode 'offline' blocks all outbound requests")

        origin = f"{scheme}://{host}:{port}"
        if origin not in self.allowed_endpoints:
            raise EgressBlockedError(f"origin {origin!r} is not in allowed_endpoints")

        if self.mode == "lan_only":
            if not _is_private_or_loopback(host):
                raise EgressBlockedError(
                    f"host {host!r} is not a private/loopback IP literal (lan_only mode)"
                )

        return host, port

    def is_allowed(self, url: str) -> bool:
        try:
            self.validate_url(url)
            return True
        except EgressBlockedError:
            return False
