"""Tests for the content-addressed fetch cache and offline mode. No network."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from resnyn import config
from resnyn.sources import cache
from resnyn.sources import fetch as fetch_mod
from resnyn.sources.fetch import httpx

URL = "https://public.example/page?token=secret"
HTML = "<title>T</title><p>Body text here.</p>"


@pytest.fixture
def web():
    """A mock site that counts requests; the hostname resolves to a public address."""
    calls: list[httpx.Request] = []
    body = {"html": HTML}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, headers={"content-type": "text/html"}, text=body["html"])

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    client.calls, client.body = calls, body
    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]):
        yield client


def _age_entry(url: str, hours: float) -> None:
    """Backdate a cache entry."""
    path = cache._entry_path(url)
    entry = json.loads(path.read_text())
    entry["fetched_at"] = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    path.write_text(json.dumps(entry))


def test_store_and_load_round_trip(isolated_fetch_cache):
    stored = cache.store(URL, "https://public.example/page", b"hello", "text/plain", "utf-8")
    assert (isolated_fetch_cache / "blobs" / stored["sha256"]).read_bytes() == b"hello"
    hit = cache.load(URL)
    assert hit["body"] == b"hello" and hit["url"] == "https://public.example/page"
    assert cache.load("https://public.example/other") is None
    assert cache.count() == 1
    # The requested URL (which may carry a token) is never written to disk.
    assert "secret" not in cache._entry_path(URL).read_text()
    assert "secret" not in cache._entry_path(URL).name


def test_same_body_is_stored_once(isolated_fetch_cache):
    cache.store("https://a.example/", "https://a.example/", b"same", "text/plain", "utf-8")
    cache.store("https://b.example/", "https://b.example/", b"same", "text/plain", "utf-8")
    assert len(list((isolated_fetch_cache / "blobs").iterdir())) == 1 and cache.count() == 2


def test_stale_altered_and_corrupt_entries_miss(isolated_fetch_cache):
    stored = cache.store(URL, URL, b"hello", "text/plain", "utf-8")
    _age_entry(URL, 30)
    assert cache.load(URL, max_age_hours=24) is None
    assert cache.load(URL) is not None
    (isolated_fetch_cache / "blobs" / stored["sha256"]).write_bytes(b"tampered")
    assert cache.load(URL) is None
    cache._entry_path(URL).write_text("{not json")
    assert cache.load(URL) is None


async def test_fetch_uses_cache_until_refresh(web):
    first = await fetch_mod.fetch(URL, web)
    assert first["cached_at"] == "" and len(first["body_sha256"]) == 64
    web.body["html"] = "<title>T2</title><p>Changed text.</p>"
    second = await fetch_mod.fetch(URL, web)
    assert len(web.calls) == 1
    assert second["cached_at"] and second["text"] == first["text"]
    assert second["body_sha256"] == first["body_sha256"]
    third = await fetch_mod.fetch(URL, web, refresh=True)
    assert len(web.calls) == 2 and "Changed text." in third["text"]
    assert third["cached_at"] == ""


async def test_fetch_refetches_expired_entry(web):
    await fetch_mod.fetch(URL, web)
    _age_entry(URL, 25)
    page = await fetch_mod.fetch(URL, web)
    assert len(web.calls) == 2 and page["cached_at"] == ""


async def test_offline_serves_any_age_and_never_requests(web, monkeypatch):
    await fetch_mod.fetch(URL, web)
    _age_entry(URL, 24 * 365)
    monkeypatch.setattr(config, "OFFLINE", True)
    page = await fetch_mod.fetch(URL, web, refresh=True)
    assert "Body text here." in page["text"] and page["cached_at"]
    with pytest.raises(fetch_mod.FetchError, match="offline"):
        await fetch_mod.fetch("https://public.example/never-seen", web)
    assert len(web.calls) == 1


async def test_unreadable_response_is_not_cached(web):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "image/png"}, content=b"\x89PNG")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with pytest.raises(fetch_mod.FetchError, match="unsupported"):
        await fetch_mod.fetch(URL, client)
    assert cache.count() == 0


async def test_fetch_tool_replays_offline(web, tmp_path, monkeypatch):
    """A run fetched online can be rebuilt offline with identical document text."""
    from fastmcp import Client
    from fastmcp.exceptions import ToolError

    from resnyn.runs import store
    from resnyn.server import mcp
    from tests.conftest import call

    monkeypatch.setattr(config, "RUNS_DIR", str(tmp_path / "runs"))
    store._open_runs.clear()
    real_fetch = fetch_mod.fetch
    monkeypatch.setattr(fetch_mod, "fetch",
                        lambda url, refresh=False: real_fetch(url, web, refresh))

    async with Client(mcp) as client:
        async def fetch_in_new_run() -> tuple[dict, str]:
            run_id = (await call(client, "start_run", {"question": "q"}))["run_id"]
            doc = await call(client, "fetch", {"run_id": run_id, "url": URL})
            return doc, store.Run.open(run_id).document_text(doc["doc_id"])

        live, live_text = await fetch_in_new_run()
        assert live["cached_at"] == ""
        monkeypatch.setattr(config, "OFFLINE", True)
        replayed, replayed_text = await fetch_in_new_run()
        assert replayed["cached_at"] and replayed_text == live_text
        assert len(web.calls) == 1
        with pytest.raises(ToolError, match="RESNYN_OFFLINE"):
            await client.call_tool("search_papers", {"query": "x"})
        with pytest.raises(ToolError, match="RESNYN_OFFLINE"):
            await client.call_tool("search_web", {"query": "x"})
