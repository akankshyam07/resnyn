"""Firecrawl deep-read wrapper — scrapes a URL and returns full markdown content."""

import asyncio
import ipaddress
import logging
import socket
from urllib.parse import urlparse

from resnyn import config
from resnyn.agent.schemas import DeepReadResult
from resnyn.tools.url_safety import safe_source_url

logger = logging.getLogger(__name__)

_ALLOWED_SCHEMES = {"http", "https"}
_LOCALHOST_NAMES = {"localhost", "localhost.localdomain"}
_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
}
_METADATA_HOSTS = {
    "metadata.google.internal",
}


def _redact_url_for_log(url: str) -> str:
    """Remove query params and fragments before a URL reaches logs."""
    return safe_source_url(url)


def _resolve_hostname(hostname: str) -> list[str]:
    """Resolve a hostname to IP strings. Kept small so tests can mock DNS."""
    infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    return sorted({info[4][0] for info in infos})


def _is_unsafe_ip(ip: str) -> bool:
    address = ipaddress.ip_address(ip)
    return (
        address in _METADATA_IPS
        or address.is_loopback
        or address.is_private
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


def _validate_public_http_url(url: str) -> None:
    """Reject non-public HTTP(S) URLs before handing them to a scraper service."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise ValueError("URL must use http or https")
    if not parsed.hostname:
        raise ValueError("URL must include a hostname")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname in _LOCALHOST_NAMES or hostname.endswith(".localhost"):
        raise ValueError("Localhost URLs are not allowed")
    if hostname in _METADATA_HOSTS:
        raise ValueError("Cloud metadata URLs are not allowed")

    try:
        addresses = [str(ipaddress.ip_address(hostname))]
    except ValueError:
        try:
            addresses = _resolve_hostname(hostname)
        except socket.gaierror as exc:
            raise ValueError("URL hostname could not be resolved") from exc

    if not addresses:
        raise ValueError("URL hostname could not be resolved")
    if any(_is_unsafe_ip(address) for address in addresses):
        raise ValueError("Private, local, or internal URLs are not allowed")


def _metadata_value(meta: object, *names: str) -> str:
    for name in names:
        if isinstance(meta, dict):
            value = meta.get(name)
        else:
            value = getattr(meta, name, None)
        if isinstance(value, str) and value:
            return value
    return ""


def _response_metadata(response: object) -> object:
    if hasattr(response, "metadata"):
        return response.metadata
    if isinstance(response, dict):
        return response.get("metadata", {})
    return {}


def _validated_final_url_if_available(response: object) -> str:
    meta = _response_metadata(response)
    final_url = _metadata_value(
        meta,
        "url",
        "sourceURL",
        "source_url",
        "finalUrl",
        "final_url",
    )
    if final_url:
        _validate_public_http_url(final_url)
        return safe_source_url(final_url)
    return ""


async def read(url: str) -> DeepReadResult:
    """Scrape a URL with Firecrawl and return its full markdown content."""
    safe_url = _redact_url_for_log(url)
    logger.debug("deep_read.read url=%r", safe_url)
    if not config.FIRECRAWL_API_KEY:
        raise ValueError("FIRECRAWL_API_KEY is not set")
    _validate_public_http_url(url)
    try:
        from firecrawl import FirecrawlApp
    except ImportError as exc:
        raise RuntimeError("Deep read needs: pip install 'resnyn[search]'") from exc
    try:
        app = FirecrawlApp(api_key=config.FIRECRAWL_API_KEY)
        response = await asyncio.to_thread(
            app.scrape_url,
            url,
            formats=["markdown"],
        )
        # Firecrawl owns redirect handling. Validate a final URL when the SDK exposes one;
        # otherwise redirect safety depends on Firecrawl's own SSRF protections.
        source_url = _validated_final_url_if_available(response) or safe_source_url(url)
        # firecrawl-py v2 returns a ScrapeResponse with Pydantic metadata object
        if hasattr(response, "markdown"):
            markdown = response.markdown or ""
            meta = response.metadata
            # DocumentMetadata is a Pydantic model — use attribute access
            if hasattr(meta, "title"):
                title = meta.title or ""
                description = meta.description or ""
            elif isinstance(meta, dict):
                title = meta.get("title", "")
                description = meta.get("description", "")
            else:
                title = description = ""
        else:
            # dict-style fallback (older client versions)
            markdown = response.get("markdown", "")
            title = response.get("metadata", {}).get("title", "")
            description = response.get("metadata", {}).get("description", "")

        result: DeepReadResult = {
            "url": source_url,
            "markdown": markdown,
            "title": title,
            "description": description,
        }
        logger.debug(
            "deep_read.read url=%r got %d chars", safe_url, len(markdown)
        )
        return result
    except ValueError:
        raise
    except Exception as exc:
        logger.error(
            "deep_read.read error (url=%r, exc_type=%s)",
            safe_url,
            type(exc).__name__,
        )
        raise


async def read_many(urls: list[str]) -> list[DeepReadResult]:
    """Deep-read multiple URLs in parallel. Skips URLs that fail."""
    raw = await asyncio.gather(*[read(url) for url in urls], return_exceptions=True)
    out: list[DeepReadResult] = []
    for url, result in zip(urls, raw):
        if isinstance(result, Exception):
            logger.warning(
                "deep_read.read_many: skipping %r (exc_type=%s)",
                _redact_url_for_log(url),
                type(result).__name__,
            )
        else:
            out.append(result)
    return out
