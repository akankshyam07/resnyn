"""Tests for the keyless sources added after phase 2 core: Crossref, Semantic Scholar,
retry with backoff, and local files. Every network call is mocked."""

from unittest.mock import AsyncMock

import pytest

from resnyn.sources import local, scholarly
from resnyn.sources.fetch import httpx

CROSSREF_ITEM = {
    "DOI": "10.48550/arXiv.2402.14207",
    "URL": "https://doi.org/10.48550/arxiv.2402.14207",
    "title": ["Assisting in Writing  Wikipedia-like Articles"],
    "author": [{"given": "Yijia", "family": "Shao"}, {"name": "Stanford OVAL"}],
    "issued": {"date-parts": [[2024, 2]]},
    "abstract": "<jats:p>We study &amp; build <jats:italic>STORM</jats:italic>.</jats:p>",
    "is-referenced-by-count": 42,
    "link": [{"URL": "https://example.org/x.xml", "content-type": "text/xml"},
             {"URL": "https://example.org/x.pdf", "content-type": "application/pdf"}],
}
S2_PAPER = {
    "title": "STORM", "url": "https://www.semanticscholar.org/paper/abc",
    "abstract": "An  abstract.", "authors": [{"name": "Yijia Shao"}], "year": 2024,
    "publicationDate": None, "externalIds": {"DOI": "10.1/x", "ArXiv": "2402.14207"},
    "citationCount": 7, "openAccessPdf": None,
}


@pytest.fixture
def api(monkeypatch):
    """Serve scripted responses to scholarly._get_json and record requests and sleeps."""
    calls: list[httpx.Request] = []
    sleep = AsyncMock()

    def install(*responses: httpx.Response) -> None:
        queue = list(responses)

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return queue.pop(0)

        monkeypatch.setattr(scholarly, "_client", lambda: httpx.AsyncClient(
            transport=httpx.MockTransport(handler)))

    monkeypatch.setattr(scholarly.asyncio, "sleep", sleep)
    install.calls = calls
    install.sleep = sleep
    return install


async def test_crossref_search_maps_fields(api):
    api(httpx.Response(200, json={"message": {"items": [CROSSREF_ITEM, {}]}}))
    paper, empty = await scholarly.search("storm", "crossref", 5)
    assert api.calls[0].url.host == "api.crossref.org"
    assert api.calls[0].url.params["rows"] == "5"
    assert paper["title"] == "Assisting in Writing Wikipedia-like Articles"
    assert paper["authors"] == ["Yijia Shao", "Stanford OVAL"]
    assert paper["published"] == "2024-02"
    assert paper["abstract"] == "We study & build STORM ."
    assert paper["pdf_url"] == "https://example.org/x.pdf"
    assert paper["arxiv_id"] == "2402.14207" and paper["cited_by"] == 42
    assert empty["title"] == "" and empty["url"] == "" and empty["published"] == ""


async def test_semantic_scholar_search_maps_fields(api):
    api(httpx.Response(200, json={"total": 1, "data": [S2_PAPER]}))
    [paper] = await scholarly.search("storm", "semantic_scholar")
    assert api.calls[0].url.host == "api.semanticscholar.org"
    assert paper["published"] == "2024" and paper["pdf_url"] == ""
    assert paper["doi"] == "10.1/x" and paper["arxiv_id"] == "2402.14207"
    assert paper["abstract"] == "An abstract." and paper["cited_by"] == 7


async def test_semantic_scholar_no_results(api):
    api(httpx.Response(200, json={"total": 0}))
    assert await scholarly.search("nothing", "semantic_scholar") == []


async def test_backoff_retries_429_and_5xx_then_succeeds(api):
    api(httpx.Response(429), httpx.Response(503, headers={"retry-after": "7"}),
        httpx.Response(200, json={"data": []}))
    assert await scholarly.search_semantic_scholar("q") == []
    assert len(api.calls) == 3
    assert [c.args[0] for c in api.sleep.await_args_list] == [1.0, 7.0]


async def test_backoff_caps_retry_after_and_gives_up(api):
    api(*[httpx.Response(429, headers={"retry-after": "3600"})] * 4)
    with pytest.raises(scholarly.SearchError, match="HTTP 429 .rate limited"):
        await scholarly.search_crossref("q")
    assert len(api.calls) == scholarly.MAX_RETRIES + 1
    assert all(c.args[0] == scholarly.MAX_RETRY_WAIT for c in api.sleep.await_args_list)


async def test_client_errors_are_not_retried(api):
    api(httpx.Response(400))
    with pytest.raises(scholarly.SearchError, match="OpenAlex returned HTTP 400"):
        await scholarly.search_openalex("q")
    assert len(api.calls) == 1 and api.sleep.await_count == 0


async def test_unreadable_json_is_an_error(api):
    api(httpx.Response(200, text="<html>maintenance</html>"))
    with pytest.raises(scholarly.SearchError, match="unreadable"):
        await scholarly.search_crossref("q")


# ── local files ──────────────────────────────────────────────────────────────

@pytest.fixture
def folder(tmp_path):
    """A folder with supported, unsupported, hidden, empty and symlinked files."""
    root = tmp_path / "notes"
    (root / "sub").mkdir(parents=True)
    (root / ".git").mkdir()
    (root / "a.md").write_text("# Alpha\n\nPgvector supports HNSW indexes for fast search.")
    (root / "sub" / "b.html").write_text(
        "<html><title>Beta page</title><nav>Menu</nav><p>Pinecone is managed.</p></html>")
    (root / "empty.txt").write_text("   ")
    (root / "key.pem").write_text("-----BEGIN PRIVATE KEY-----")
    (root / ".git" / "c.md").write_text("hidden notes that must not be read")
    (root / "link.md").symlink_to(root / "key.pem")
    return root


def test_collect_filters_and_orders(folder):
    files, truncated = local.collect(str(folder))
    assert [f.name for f in files] == ["a.md", "empty.txt", "b.html"]
    assert truncated is False


def test_collect_rejects_missing_and_unsupported(folder):
    with pytest.raises(local.LocalError, match="no such"):
        local.collect(str(folder / "nope.md"))
    with pytest.raises(local.LocalError, match="unsupported file type"):
        local.collect(str(folder / "key.pem"))


def test_collect_truncates(folder, monkeypatch):
    monkeypatch.setattr(local, "MAX_FILES", 1)
    files, truncated = local.collect(str(folder))
    assert len(files) == 1 and truncated is True


def test_read_extracts_text_and_titles(folder):
    page = local.read(folder / "a.md")
    assert page["title"] == "a.md" and page["url"].startswith("file:///")
    assert "HNSW indexes" in page["text"]
    html_page = local.read(folder / "sub" / "b.html")
    assert html_page["title"] == "Beta page" and "Menu" not in html_page["text"]


def test_read_refuses_oversized_file(folder, monkeypatch):
    monkeypatch.setattr(local, "MAX_BYTES", 10)
    with pytest.raises(local.LocalError, match="larger than"):
        local.read(folder / "a.md")


async def test_add_files_and_search_papers_through_mcp(folder, tmp_path, monkeypatch, api):
    import json

    from fastmcp import Client
    from fastmcp.exceptions import ToolError

    from resnyn import config
    from resnyn.runs import store
    from resnyn.server import mcp
    from tests.conftest import call

    monkeypatch.setattr(config, "RUNS_DIR", str(tmp_path / "runs"))
    store._open_runs.clear()
    api(httpx.Response(200, json={"message": {"items": [CROSSREF_ITEM]}}))

    async with Client(mcp) as client:
        papers = await call(client, "search_papers", {
            "query": "storm", "source": "crossref"})
        assert "<untrusted_source" in papers[0]["abstract"]

        run_id = (await call(client, "start_run", {"question": "local?"}))["run_id"]
        result = await call(client, "add_files", {
            "run_id": run_id, "path": str(folder)})
        assert [d["doc_id"] for d in result["added"]] == ["d1", "d2"]
        assert "<untrusted_source" in result["added"][0]["preview"]
        assert [s["reason"] for s in result["skipped"]] == ["no readable text"]

        claim = await call(client, "add_claim", {
            "run_id": run_id, "claim": "Pgvector has HNSW.",
            "evidence": [{"doc_id": "d1", "quote": "Pgvector supports HNSW indexes"}]})
        assert claim["id"] == "c1"

        with pytest.raises(ToolError, match="unsupported file type"):
            await client.call_tool("add_files", {
                "run_id": run_id, "path": str(folder / "key.pem")})

    trace = (tmp_path / "runs" / run_id / "trace.jsonl").read_text().splitlines()
    assert "add_files" in [json.loads(line)["tool"] for line in trace]
