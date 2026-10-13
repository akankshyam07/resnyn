"""Helpers for keeping externally supplied URLs out of logs and persisted output."""

from urllib.parse import urlparse, urlunparse

_SOURCE_URL_SCHEMES = {"http", "https"}


def safe_source_url(url: str) -> str:
    """Strip credentials, query parameters, and fragments from public source URLs."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in _SOURCE_URL_SCHEMES or not parsed.netloc:
        return url

    hostname = parsed.hostname
    if not hostname:
        return url

    host = hostname.lower()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"

    try:
        port = parsed.port
    except ValueError:
        port = None

    netloc = f"{host}:{port}" if port else host
    return urlunparse((parsed.scheme.lower(), netloc, parsed.path or "", "", "", ""))
