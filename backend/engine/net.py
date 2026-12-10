"""Outbound-request safety: block private/loopback targets (SSRF) unless explicitly allowed."""
import ipaddress
import socket
from urllib.parse import urlparse

from backend import config


def check_url(url: str, allow_private: bool | None = None) -> None:
    if allow_private is None:
        allow_private = config.ALLOW_PRIVATE_URLS
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Only absolute http(s) URLs are allowed")
    if allow_private:
        return
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(parsed.hostname, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ValueError(f"Cannot resolve host '{parsed.hostname}'") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global:
            raise ValueError(
                f"Blocked: '{parsed.hostname}' resolves to a non-public address "
                "(set AUTOLOGIK_ALLOW_PRIVATE_URLS=true to allow)"
            )
