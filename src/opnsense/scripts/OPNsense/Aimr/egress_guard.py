"""Egress guard: strict outbound network policy for os-aimr (pure stdlib)."""

from __future__ import annotations

import ipaddress
import ssl
import urllib.request
from urllib.parse import urlparse

_DEFAULT_PORTS = {"http": 80, "https": 443}
_VALID_MODES = {"offline", "lan_only", "restricted_external"}


class EgressBlockedError(PermissionError):
    """Raised whenever an outbound URL or SMTP target violates egress policy."""


def _canonical_origin(url: str) -> tuple[str, str, int]:
    """Return canonical (scheme, host, port) for an http/https URL."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise EgressBlockedError(f"scheme {parsed.scheme!r} not allowed; only http/https")
    host = (parsed.hostname or "").lower()
    if not host:
        raise EgressBlockedError("URL has no host")
    try:
        port = parsed.port if parsed.port is not None else _DEFAULT_PORTS[scheme]
    except ValueError as exc:
        raise EgressBlockedError(f"invalid port in URL: {exc}") from exc
    return scheme, host, port


def _format_origin(scheme: str, host: str, port: int) -> str:
    if ":" in host and not host.startswith("["):
        return f"{scheme}://[{host}]:{port}"
    return f"{scheme}://{host}:{port}"


def _is_safe_lan_ip(host: str) -> bool:
    """True strictly for RFC1918 / ULA private or loopback IP literals (never link-local/0.0.0.0)."""
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False  # Reject hostnames in lan_only mode to prevent DNS rebinding/bypass
    if addr.is_link_local or addr.is_unspecified or addr.is_multicast:
        return False
    return bool(addr.is_private or addr.is_loopback)


class EgressGuard:
    """Validates outbound HTTP(S) URLs and SMTP endpoints against egress policy."""

    def __init__(self, mode: str = "offline", allowed_endpoints: list[str] | None = None):
        norm_mode = (mode or "offline").strip().lower()
        self.mode = norm_mode if norm_mode in _VALID_MODES else "offline"
        self.allowed_endpoints: set[str] = set()
        self.allowed_hosts_ports: set[tuple[str, int]] = set()
        for entry in allowed_endpoints or []:
            ep = entry.strip()
            if not ep:
                continue
            try:
                scheme, host, port = _canonical_origin(ep)
                self.allowed_endpoints.add(_format_origin(scheme, host, port))
                self.allowed_hosts_ports.add((host, port))
            except EgressBlockedError:
                # Also accept bare host:port entries for SMTP relay allowlists
                if ":" in ep and "://" not in ep:
                    h, _, p_str = ep.rpartition(":")
                    try:
                        self.allowed_hosts_ports.add((h.strip("[]").lower(), int(p_str)))
                    except ValueError:
                        continue

    def validate_url(self, url: str) -> tuple[str, int]:
        """Validate an http/https URL; return (host, port) or raise EgressBlockedError."""
        scheme, host, port = _canonical_origin(url)

        if self.mode == "offline":
            raise EgressBlockedError("egress mode 'offline' blocks all outbound requests")

        origin = _format_origin(scheme, host, port)
        if origin not in self.allowed_endpoints:
            raise EgressBlockedError(f"origin {origin!r} is not in allowed_endpoints")

        if self.mode == "lan_only":
            if not _is_safe_lan_ip(host):
                raise EgressBlockedError(
                    f"host {host!r} is not a private/loopback IP literal (lan_only mode)"
                )

        return host, port

    def validate_smtp(
        self,
        host: str,
        port: int,
        allow_local_postfix: bool = False,
    ) -> tuple[str, int]:
        """Validate an SMTP target host/port against egress policy."""
        clean_host = (host or "").strip("[]").lower()
        clean_port = int(port)
        if not clean_host:
            raise EgressBlockedError("SMTP host is empty")

        is_loopback = clean_host in ("127.0.0.1", "::1", "localhost")
        if self.mode == "offline":
            if allow_local_postfix and is_loopback:
                return clean_host, clean_port
            raise EgressBlockedError("egress mode 'offline' blocks outbound SMTP")

        if self.mode == "lan_only":
            if not (allow_local_postfix and is_loopback):
                if (clean_host, clean_port) not in self.allowed_hosts_ports:
                    raise EgressBlockedError(
                        f"SMTP target {clean_host}:{clean_port} is not in allowed_endpoints"
                    )
                if not _is_safe_lan_ip(clean_host):
                    raise EgressBlockedError(
                        f"SMTP host {clean_host!r} is not a private/loopback IP literal (lan_only mode)"
                    )
            return clean_host, clean_port

        # restricted_external
        if (clean_host, clean_port) not in self.allowed_hosts_ports:
            raise EgressBlockedError(
                f"SMTP target {clean_host}:{clean_port} is not in allowed_endpoints"
            )
        return clean_host, clean_port

    def is_allowed(self, url: str) -> bool:
        try:
            self.validate_url(url)
            return True
        except EgressBlockedError:
            return False


class _GuardedRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Blocks all HTTP redirects to prevent bypassing egress_guard allowlists."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise EgressBlockedError(f"HTTP redirect ({code}) blocked by egress_guard: {newurl}")


def build_safe_opener(verify_tls: bool = True) -> urllib.request.OpenerDirector:
    """Build a urllib opener with strict TLS verification and redirects disabled."""
    ctx = ssl.create_default_context() if verify_tls else ssl.create_default_context()
    https_handler = urllib.request.HTTPSHandler(context=ctx)
    return urllib.request.build_opener(https_handler, _GuardedRedirectHandler())
