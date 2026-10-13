"""Tests for tools/deep_read.py — SSRF guardrails around scrape URLs."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest


def test_validate_public_http_url_accepts_public_hostname_with_mocked_dns():
    from resnyn.tools.deep_read import _validate_public_http_url

    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]):
        _validate_public_http_url("https://example.com/path?token=secret")


def test_redact_url_for_log_strips_userinfo_query_and_fragment():
    from resnyn.tools.deep_read import _redact_url_for_log

    assert (
        _redact_url_for_log("https://user:pass@example.com:8443/path?token=secret#frag")
        == "https://example.com:8443/path"
    )


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/file",
        "http://localhost/path",
        "http://service.localhost/path",
        "http://127.0.0.1/path",
        "http://10.0.0.1/path",
        "http://172.16.0.1/path",
        "http://192.168.1.1/path",
        "http://169.254.169.254/latest/meta-data/",
        "http://0.0.0.0/path",
        "not a url",
    ],
)
def test_validate_public_http_url_rejects_unsafe_urls(url):
    from resnyn.tools.deep_read import _validate_public_http_url

    with pytest.raises(ValueError):
        _validate_public_http_url(url)


def test_validate_public_http_url_rejects_hostname_resolving_to_private_ip():
    from resnyn.tools.deep_read import _validate_public_http_url

    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34", "10.0.0.2"]):
        with pytest.raises(ValueError, match="Private"):
            _validate_public_http_url("https://example.com")


def test_validate_public_http_url_rejects_unresolved_hostname():
    import socket

    from resnyn.tools.deep_read import _validate_public_http_url

    with patch("resnyn.tools.deep_read._resolve_hostname", side_effect=socket.gaierror):
        with pytest.raises(ValueError, match="resolved"):
            _validate_public_http_url("https://example.com")


@pytest.mark.asyncio
async def test_read_does_not_call_firecrawl_for_unsafe_url():
    from resnyn.tools.deep_read import read

    with (
        patch("resnyn.tools.deep_read.config") as mock_config,
        patch("firecrawl.FirecrawlApp") as mock_firecrawl,
    ):
        mock_config.FIRECRAWL_API_KEY = "stub"
        with pytest.raises(ValueError):
            await read("http://127.0.0.1/secret")

    mock_firecrawl.assert_not_called()


@pytest.mark.asyncio
async def test_read_uses_mocked_firecrawl_for_safe_url():
    from resnyn.tools.deep_read import read

    response = SimpleNamespace(
        markdown="# Page",
        metadata=SimpleNamespace(
            title="Title",
            description="Description",
            sourceURL="https://example.com/final",
        ),
    )
    mock_app = MagicMock()
    mock_app.scrape_url.return_value = response

    with (
        patch("resnyn.tools.deep_read.config") as mock_config,
        patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]),
        patch("firecrawl.FirecrawlApp", return_value=mock_app),
    ):
        mock_config.FIRECRAWL_API_KEY = "stub"
        result = await read("https://example.com/start?api_key=secret#frag")

    assert result == {
        "url": "https://example.com/final",
        "markdown": "# Page",
        "title": "Title",
        "description": "Description",
    }
    mock_app.scrape_url.assert_called_once_with(
        "https://example.com/start?api_key=secret#frag",
        formats=["markdown"],
    )


@pytest.mark.asyncio
async def test_read_rejects_unsafe_final_url_from_firecrawl_metadata():
    from resnyn.tools.deep_read import read

    response = SimpleNamespace(
        markdown="# Page",
        metadata=SimpleNamespace(
            title="Title",
            description="Description",
            sourceURL="http://169.254.169.254/latest/meta-data/",
        ),
    )
    mock_app = MagicMock()
    mock_app.scrape_url.return_value = response

    with (
        patch("resnyn.tools.deep_read.config") as mock_config,
        patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]),
        patch("firecrawl.FirecrawlApp", return_value=mock_app),
    ):
        mock_config.FIRECRAWL_API_KEY = "stub"
        with pytest.raises(ValueError):
            await read("https://example.com/start")


@pytest.mark.asyncio
async def test_read_strips_secret_query_when_final_url_unavailable():
    from resnyn.tools.deep_read import read

    response = SimpleNamespace(
        markdown="# Page",
        metadata=SimpleNamespace(title="Title", description="Description"),
    )
    mock_app = MagicMock()
    mock_app.scrape_url.return_value = response

    with (
        patch("resnyn.tools.deep_read.config") as mock_config,
        patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]),
        patch("firecrawl.FirecrawlApp", return_value=mock_app),
    ):
        mock_config.FIRECRAWL_API_KEY = "stub"
        result = await read("https://user:pass@example.com/start?api_key=secret#frag")

    assert result["url"] == "https://example.com/start"
