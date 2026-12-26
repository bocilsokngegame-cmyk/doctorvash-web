from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

_HEX_COLOR_RE = re.compile(r"^#?[0-9A-Fa-f]{6}$")
_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "metadata.google.internal"}


def has_manage_guild(permissions: int | str) -> bool:
    """Check whether Discord guild permission bitmask grants Administrator (0x8) or Manage Guild (0x20)."""
    try:
        perm_int = int(permissions)
    except (TypeError, ValueError):
        return False
    return bool((perm_int & 0x8) or (perm_int & 0x20))


def parse_hex_color(value: str | None, fallback: str = "#F5F5F0") -> str:
    """Strictly validate and normalize #RRGGBB hex color values."""
    if not value:
        return fallback.upper()
    cleaned = value.strip()
    if not _HEX_COLOR_RE.match(cleaned):
        return fallback.upper()
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    return cleaned.upper()


def validate_external_image_url(url: str | None) -> bool:
    """Allow only safe public http(s) URLs and block SSRF targets (loopback/private/link-local)."""
    if not url:
        return False
    raw = url.strip()
    if len(raw) > 1024:
        return False
    try:
        parsed = urlparse(raw)
    except ValueError:
        return False
    if parsed.scheme.lower() not in {"http", "https"}:
        return False
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            return False
    except ValueError:
        # Hostname is a domain name, not an IP literal.
        pass
    return True
