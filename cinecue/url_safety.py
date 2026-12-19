"""Guardrails before fetching user-supplied URLs."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

ALLOWED_SCHEMES = frozenset({"https"})
DEFAULT_MAX_REDIRECTS = 10


class UnsafeUrlError(ValueError):
    pass


def _is_blocked_ip(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UnsafeUrlError(f"Cannot resolve host: {host}") from exc

    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return True
    return False


def validate_https_url(url: str, *, allowed_hosts: frozenset[str] | None = None) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise UnsafeUrlError(f"Scheme not allowed: {parsed.scheme!r} (https only)")
    if not parsed.hostname:
        raise UnsafeUrlError("URL must include a hostname")
    host = parsed.hostname.lower()
    if allowed_hosts is not None and host not in allowed_hosts:
        raise UnsafeUrlError(f"Host not in allowlist: {host}")
    if _is_blocked_ip(host):
        raise UnsafeUrlError(f"Host resolves to a blocked address: {host}")
    return url.strip()


def bookmyshow_venue_url(
    region_code: str,
    venue_slug: str,
    venue_code: str,
    date_code: str,
) -> str:
    url = (
        f"https://in.bookmyshow.com/cinemas/{region_code}/{venue_slug}/"
        f"buytickets/{venue_code}/{date_code}"
    )
    return validate_https_url(url, allowed_hosts=frozenset({"in.bookmyshow.com"}))
