"""Tests for research runs: text helpers, evidence ledger, report rendering and MCP tools."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from resnyn.runs import text as textutil
from resnyn.sources.fetch import httpx

DOC_A = (
    "Pgvector adds vector similarity search to PostgreSQL. It supports HNSW and IVFFlat "
    "indexes.\n\nIn our benchmark, HNSW queries returned in 4 ms at 95% recall on one "
    "million vectors. IVFFlat was faster to build but slower to query."
)
DOC_B = (
    "Pinecone is a managed vector database. Customers do not run any servers.\n\n"
    "Pricing is based on read units and storage, which can be costly at scale."
)


@pytest.fixture
def runs_dir(tmp_path, monkeypatch):
    """Point RUNS_DIR at a temp directory and forget runs cached by earlier tests."""
    from resnyn import config
    from resnyn.runs import store

    monkeypatch.setattr(config, "RUNS_DIR", str(tmp_path / "runs"))
    store._open_runs.clear()
    return tmp_path / "runs"


# ── text helpers ─────────────────────────────────────────────────────────────

def test_split_passages_offsets_index_original_text():
    spans = textutil.split_passages(DOC_A, target=80)
    assert len(spans) >= 3
    for start, end in spans:
        piece = DOC_A[start:end]
        assert piece == piece.strip() and piece
    assert DOC_A[spans[0][0]:spans[0][1]].startswith("Pgvector")


def test_split_passages_packs_short_paragraphs():
    menu = "\n\n".join(f"Item {i}" for i in range(30))
    spans = textutil.split_passages(menu, target=100)
    assert len(spans) < 10
    assert menu[spans[0][0]:spans[0][1]].startswith("Item 0\n\nItem 1")


def test_arxiv_query_ands_terms():
    from resnyn.sources.scholarly import _arxiv_query

    assert _arxiv_query("STORM wikipedia-like articles") == (
        "all:STORM AND all:wikipedia-like AND all:articles")


def test_split_passages_empty():
    assert textutil.split_passages("") == []
    assert textutil.split_passages("\n\n  \n") == []


def test_locate_quote_exact_and_normalised():
    doc = "He said “HNSW is fast” — and  it\nwas."
    assert textutil.locate_quote(doc, "HNSW is fast")[0] == "exact"
    kind, start, end = textutil.locate_quote(doc, '"hnsw is fast" - and it was')
    assert kind == "normalised"
    assert doc[start:end] == "“HNSW is fast” — and  it\nwas"
    assert textutil.locate_quote(doc, "HNSW is slow") is None


def test_bm25_prefers_matching_passage():
    ranked = textutil.bm25_rank("hnsw recall benchmark", ["pricing storage", "hnsw recall at 95%"])
    assert ranked[0][0] == 1
    assert textutil.bm25_rank("the of", ["anything"]) == []


# ── ledger ───────────────────────────────────────────────────────────────────

def _run_with_docs():
    from resnyn.runs.store import Run

    run = Run.create("pgvector vs pinecone?", "compare", ["published after 2023"])
    a = run.add_document("https://example.com/a", "Pgvector notes", DOC_A, origin="host")
    b = run.add_document("https://example.org/b", "Pinecone notes", DOC_B, origin="host")
    run.set_outline([{"id": "perf", "heading": "Performance"},
                     {"id": "cost", "heading": "Cost"}])
    return run, a, b


def test_run_directory_layout(runs_dir):
    run, a, _ = _run_with_docs()
    assert (run.path / "manifest.json").exists()
    assert (run.path / "documents" / f"{a['id']}.txt").read_text() == DOC_A
    manifest = json.loads((run.path / "manifest.json").read_text())
    assert manifest["constraints"] == ["published after 2023"]
    assert manifest["status"] == "open"


def test_exact_and_near_duplicates(runs_dir):
    run, a, _ = _run_with_docs()
    again = run.add_document("https://mirror.example/a", "copy", DOC_A + "\n", origin="host")
    assert again["duplicate_of"] == a["id"]
    assert len(run.ledger["documents"]) == 2
    syndicated = run.add_document("https://news.example/a", "syndicated",
                                  DOC_A + " Reprinted with permission.", origin="host")
    assert syndicated["near_duplicate_of"] == a["id"]


def test_claim_quote_checking(runs_dir):
    from resnyn.runs.store import RunError

    run, a, b = _run_with_docs()
    claim = run.add_claim(
        "HNSW in pgvector hit 4 ms at 95% recall on 1M vectors.",
        [{"doc_id": a["id"], "quote": "HNSW queries returned in 4 ms at 95% recall"}],
        section="perf",
    )
    assert claim["id"] == "c1"
    evidence = claim["evidence"][0]
    assert evidence["match"] == "exact"
    assert evidence["passage_id"].startswith(f"{a['id']}:p")
    assert DOC_A[evidence["start"]:evidence["end"]] == evidence["quote"]

    with pytest.raises(RunError, match="not found"):
        run.add_claim("made up", [{"doc_id": a["id"], "quote": "HNSW returned in 1 ms always"}])
    with pytest.raises(RunError, match="at least 3 words"):
        run.add_claim("short", [{"doc_id": a["id"], "quote": "HNSW"}])
    with pytest.raises(RunError, match="unknown section"):
        run.add_claim("x", [{"doc_id": b["id"], "quote": "Pinecone is a managed"}], section="nope")
    with pytest.raises(RunError, match="unknown doc_id"):
        run.add_claim("x", [{"doc_id": "d99", "quote": "a b c d"}])
    assert len(run.ledger["claims"]) == 1


def test_independent_sources_collapse_near_duplicates(runs_dir):
    run, a, _ = _run_with_docs()
    copy = run.add_document("https://news.example/a", "syndicated",
                            DOC_A + " Reprinted with permission.", origin="host")
    claim = run.add_claim("HNSW is supported.", [
        {"doc_id": a["id"], "quote": "It supports HNSW and IVFFlat indexes"},
        {"doc_id": copy["id"], "quote": "It supports HNSW and IVFFlat indexes"},
    ])
    assert claim["independent_sources"] == 1


def test_sufficiency_and_stats(runs_dir):
    run, a, b = _run_with_docs()
    c1 = run.add_claim("Pgvector supports HNSW.", [
        {"doc_id": a["id"], "quote": "It supports HNSW and IVFFlat indexes"}], section="perf")
    c2 = run.add_claim("IVFFlat queries are slower.", [
        {"doc_id": a["id"], "quote": "IVFFlat was faster to build but slower to query"}],
        section="perf")
    c3 = run.add_claim("Pinecone pricing uses read units.", [
        {"doc_id": b["id"], "quote": "Pricing is based on read units and storage"}],
        section="cost", contradicts=["c1"])
    for c in (c1, c2):
        run.record_verdict(c["id"], "supported", "quoted directly")
    run.record_verdict(c3["id"], "unsupported", "test")

    report = run.sufficiency()
    perf, cost = report["sections"]
    assert perf["supported_claims"] == 2 and perf["independent_sources"] == 1
    assert not perf["ready"] and "1/2 independent sources" in perf["missing"]
    assert cost["supported_claims"] == 0
    assert report["ready"] is False

    stats = run.stats()
    assert stats["support_rate"] == round(2 / 3, 3)
    assert stats["claims_unsupported"] == 1
    assert stats["contradictions"] == 1
    assert stats["uncited_documents"] == 0

    with pytest.raises(Exception, match="verdict must be"):
        run.record_verdict("c1", "maybe", "")


def test_runs_persist_and_reload(runs_dir):
    from resnyn.runs import store

    run, a, _ = _run_with_docs()
    run.add_claim("x is y.", [{"doc_id": a["id"], "quote": "Pgvector adds vector similarity"}])
    store._open_runs.clear()
    reloaded = store.Run.open(run.id)
    assert reloaded.ledger["claims"][0]["text"] == "x is y."
    assert store.list_runs()[0]["run_id"] == run.id
    with pytest.raises(store.RunError):
        store.Run.open("../etc")


# ── report ───────────────────────────────────────────────────────────────────

def test_report_renders_footnotes_and_warnings(runs_dir):
    from resnyn.runs import report
    from resnyn.runs.store import RunError

    run, a, b = _run_with_docs()
    c1 = run.add_claim("HNSW hits 4 ms.", [
        {"doc_id": a["id"], "quote": "HNSW queries returned in 4 ms at 95% recall"}])
    run.record_verdict(c1["id"], "supported", "")
    run.add_claim("Pinecone is managed.", [{"doc_id": b["id"], "quote": "Pinecone is a managed vector database"}])
    run.add_open_question("Cost at 100M vectors?", "no public numbers")

    result = report.render(run, "Pgvector vs Pinecone", [
        {"heading": "Performance", "body": "Pgvector is fast with HNSW [c1]. Pinecone is managed [c2, c9]."},
        {"heading": "Notes", "body": "This paragraph makes several factual statements about pricing but cites nothing at all."},
    ], summary="Short answer [c1].")

    md = (run.path / "report.md").read_text()
    assert "[^1]" in md and "[^2]" in md
    assert "“HNSW queries returned in 4 ms at 95% recall” — [Pgvector notes](https://example.com/a)" in md
    assert "Cost at 100M vectors?" in md
    assert "Short answer [^1]." in md and "[c1]" not in md
    assert "unknown claim c9 cited" in result["warnings"]
    assert "c2 is cited but has no verdict" in result["warnings"]
    assert ('section "Notes": 1 of 1 sentences cite no claims, e.g. '
            '"This paragraph makes several factual statements about pricing but cites nothing…"'
            ) in result["warnings"]
    assert not any("single source" in w for w in result["warnings"])
    stored = json.loads((run.path / "report.json").read_text())
    assert stored["run_id"] == run.id
    assert stored["sections"][0]["sources"] == [a["id"], b["id"]]
    assert stored["sections"][0]["statements"] == []  # both sentences are under eight words
    assert stored["sections"][1]["uncited_sentences"] == [
        "This paragraph makes several factual statements about pricing but cites nothing at all."]
    assert run.manifest["status"] == "finished"
    with pytest.raises(RunError, match="finished"):
        run.add_open_question("late", "")


def test_report_checks_each_sentence_and_single_source_sections(runs_dir):
    from resnyn.runs import report

    run, a, b = _run_with_docs()
    quote = {"doc_id": a["id"], "quote": "HNSW queries returned in 4 ms at 95% recall"}
    for text in ("HNSW hits 4 ms.", "Recall is 95%."):
        run.record_verdict(run.add_claim(text, [quote])["id"], "supported", "")
    body = (
        "# Not a sentence heading that is long enough to count as one\n\n"
        "Pgvector answers HNSW queries in four milliseconds on this hardware [c1]. "
        "It is therefore clearly the fastest vector index anyone has ever built. "
        "Recall stays at ninety-five percent while it does so. [c2] Short one.\n\n"
        "```\nSELECT this code block is never counted as an uncited sentence at all.\n\n"
        "It has a blank line inside and still is not prose either way.\n```\n\n"
        "| a table row with quite a few words in it that cites nothing |\n"
    )
    _, data = report.compose(run, "T", [{"heading": "Speed", "body": body}],
                             "Pgvector is fast, as the benchmark numbers in the notes show.", "now")

    section = data["sections"][0]
    assert section["sentences"] == 3
    assert section["uncited_sentences"] == [
        "It is therefore clearly the fastest vector index anyone has ever built."]
    assert section["sources"] == [a["id"]]
    assert f'section "Speed" rests on a single source ({a["id"]})' in data["warnings"]
    assert any(w.startswith("summary: 1 of 1 sentences cite no claims") for w in data["warnings"])


def test_report_single_source_ignores_near_duplicates_and_empty_bodies(runs_dir):
    from resnyn.runs import report

    run, a, _ = _run_with_docs()
    copy = run.add_document("https://mirror.example.com/a", "Mirror", DOC_A + "\n\nReposted.", "host")
    assert copy["near_duplicate_of"] == a["id"]
    run.add_claim("HNSW hits 4 ms.", [
        {"doc_id": d, "quote": "HNSW queries returned in 4 ms at 95% recall"}
        for d in (a["id"], copy["id"])])
    _, data = report.compose(run, "T", [
        {"heading": "Speed", "body": "Fast [c1]."}, {"heading": "Empty", "body": ""}], "", "now")

    assert f'section "Speed" rests on a single source ({a["id"]})' in data["warnings"]
    assert data["sections"][1] == {
        "heading": "Empty", "body": "", "sentences": 0, "uncited_sentences": [], "sources": [],
        "statements": []}


def test_report_links_statements_to_claims_quotes_and_sources(runs_dir):
    from pydantic import TypeAdapter

    from resnyn.runs import report
    from resnyn.runs.results import Report

    run, a, b = _run_with_docs()
    mirror = run.add_document("", "Mirror", DOC_A + "\n\nReposted.", "local")
    quote = "HNSW queries returned in 4 ms at 95% recall"
    run.record_verdict(run.add_claim("HNSW hits 4 ms.", [
        {"doc_id": a["id"], "quote": quote}, {"doc_id": mirror["id"], "quote": quote}])["id"],
        "supported", "")
    run.add_claim("Pinecone is managed.", [
        {"doc_id": b["id"], "quote": "Pinecone is a managed vector database"}])
    run.add_claim("Never cited.", [{"doc_id": b["id"], "quote": "Pinecone is a managed vector"}])
    body = ("Pgvector answers HNSW queries in four milliseconds on this hardware [c2, c1, c7]. "
            "Nobody has measured what happens to it beyond a billion vectors.")
    markdown, data = report.compose(run, "T", [{"heading": "Speed", "body": body}],
                                    "Pgvector is the faster of the two on this benchmark [c1].",
                                    "2026-11-21T00:00:00+00:00")

    TypeAdapter(Report).validate_python(data, strict=True)
    assert data["schema_version"] == report.SCHEMA_VERSION
    assert data["summary_statements"] == [
        {"text": "Pgvector is the faster of the two on this benchmark [c1].", "claims": ["c1"]}]
    assert [s["claims"] for s in data["sections"][0]["statements"]] == [["c2", "c1"], []]
    assert [(c["id"], c["number"]) for c in data["cited_claims"]] == [("c1", 1), ("c2", 2)]
    assert data["cited_claims"][0]["evidence"][0]["passage_id"] == f'{a["id"]}:p1'
    assert [(s["id"], s["origin"], s["claims"]) for s in data["sources"]] == [
        (a["id"], "host", ["c1"]), (mirror["id"], "local", ["c1"]), (b["id"], "host", ["c2"])]
    assert "number" not in run.ledger["claims"][0]

    # The Markdown is a function of report.json alone, after a round trip through JSON.
    assert report.to_markdown(json.loads(json.dumps(data))) == markdown
    assert "on this hardware [^2][^1]." in markdown
    assert (f"- {a['id']}: [Pgvector notes](https://example.com/a) "
            "(text supplied by the host agent; cited by 1 claim)") in markdown
    assert (f"- {mirror['id']}: Mirror (local file; cited by 1 claim; "
            f"near-duplicate of {a['id']})") in markdown
    assert f"[^1]: *supported* · “{quote}” — [Pgvector notes](https://example.com/a) · " in markdown


# ── sources ──────────────────────────────────────────────────────────────────

ARXIV_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2402.14207v2</id>
    <published>2024-02-22T00:00:00Z</published>
    <title>Assisting in Writing
      Wikipedia-like Articles</title>
    <summary>  We study how to apply LLMs. </summary>
    <author><name>Yijia Shao</name></author>
    <link title="pdf" href="http://arxiv.org/pdf/2402.14207v2"/>
  </entry>
</feed>"""


def test_parse_arxiv():
    from resnyn.sources.scholarly import SearchError, parse_arxiv

    [paper] = parse_arxiv(ARXIV_FEED)
    assert paper["arxiv_id"] == "2402.14207v2"
    assert paper["title"] == "Assisting in Writing Wikipedia-like Articles"
    assert paper["pdf_url"] == "https://arxiv.org/pdf/2402.14207v2"
    assert paper["published"] == "2024-02-22"
    with pytest.raises(SearchError, match="throttled"):
        parse_arxiv("Rate exceeded.")


def test_openalex_abstract_rebuild():
    from resnyn.sources.scholarly import _openalex_result

    work = {"display_name": "T", "doi": "https://doi.org/10.1/x", "cited_by_count": 7,
            "abstract_inverted_index": {"world": [1], "hello": [0]},
            "primary_location": {"landing_page_url": "https://pub.example/x"}}
    result = _openalex_result(work)
    assert result["abstract"] == "hello world"
    assert result["doi"] == "10.1/x" and result["cited_by"] == 7


def test_html_to_text_drops_chrome():
    from resnyn.sources.fetch import html_to_text

    html = ("<html><head><title>Page</title><meta property='article:published_time' "
            "content='2025-03-01'><script>evil()</script></head><body><nav>Menu</nav>"
            "<p>First para.</p><p>Second &amp; last.</p><footer>(c)</footer></body></html>")
    title, text, published, _, doi = html_to_text(html)
    assert title == "Page" and published == "2025-03-01" and doi == ""
    assert "First para." in text and "Second & last." in text
    assert "evil" not in text and "Menu" not in text and "(c)" not in text



@pytest.mark.parametrize("head, doi", [
    ("<meta name='citation_doi' content='10.1038/s41586-024-07000-1'>",
     "10.1038/s41586-024-07000-1"),
    ("<meta name='DC.Identifier' content='ISBN 978-3-16-148410-0'>"
     "<meta name='dc.identifier' content='doi:10.1000/xyz.123.'>", "10.1000/xyz.123"),
    ("<meta name='prism.doi' content='https://doi.org/10.1145/3600006'>", "10.1145/3600006"),
    ("<meta name='description' content='see 10.1000/not.this'>", ""),
])
def test_html_to_text_reads_the_declared_doi(head, doi):
    from resnyn.sources.fetch import html_to_text

    assert html_to_text(f"<html><head>{head}</head><body><p>x</p></body></html>",
                        extractor="stdlib")[4] == doi

async def test_fetch_revalidates_redirects():
    """A public URL redirecting to a private address must be refused."""
    from resnyn.sources import fetch as fetch_mod

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "public.example":
            return httpx.Response(302, headers={"location": "http://10.0.0.5/admin"})
        return httpx.Response(200, text="secret")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]):
        with pytest.raises(fetch_mod.FetchError, match="Private"):
            await fetch_mod.fetch("https://public.example/start", client)


async def test_fetch_follows_safe_redirect_and_extracts():
    from resnyn.sources import fetch as fetch_mod

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(301, headers={"location": "/final?utm=x"})
        return httpx.Response(200, headers={"content-type": "text/html"},
                              text="<title>T</title><p>Body text here.</p>")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]):
        page = await fetch_mod.fetch("https://public.example/start", client)
    assert page["url"] == "https://public.example/final"
    assert page["title"] == "T" and "Body text here." in page["text"]


# ── MCP surface ──────────────────────────────────────────────────────────────

async def test_full_run_through_mcp_client(runs_dir):
    from fastmcp import Client
    from fastmcp.exceptions import ToolError

    from resnyn.server import mcp
    from tests.conftest import call

    async with Client(mcp) as client:
        prompts = {p.name for p in await client.list_prompts()}
        assert {"iterative", "fact_check", "literature_review", "compare"} <= prompts

        started = await call(client, "start_run", {
            "question": "Is pgvector fast?", "playbook": "iterative", "profile": "none"})
        run_id = started["run_id"]
        assert "check_sufficiency" in started["playbook"]
        # The client's own name is kept, so runs can be compared by host.
        host = json.loads((Path(started["run_dir"]) / "manifest.json").read_text())["host"]
        assert host["name"] and set(host) == {"name", "version"}

        await client.call_tool("set_outline", {"run_id": run_id, "sections": [
            {"id": "perf", "heading": "Performance"}]})
        doc = await call(client, "add_source", {
            "run_id": run_id, "url": "https://example.com/a", "title": "notes",
            "text": DOC_A})
        assert doc["doc_id"] == "d1" and "<untrusted_source" in doc["preview"]

        hits = await call(client, "find_passages", {
            "run_id": run_id, "query": "HNSW recall"})
        assert hits[0]["doc_id"] == "d1"

        # Exact mode matches the phrase, folded like add_claim quotes; BM25 word order is lost.
        phrase = await call(client, "find_passages", {
            "run_id": run_id, "query": "4  MS at 95%", "exact": True})
        assert [h["score"] for h in phrase] == [1.0] and "4 ms at 95%" in phrase[0]["text"]
        assert await call(client, "find_passages", {
            "run_id": run_id, "query": "95 ms", "exact": True}) == []
        with pytest.raises(ToolError, match="must not be empty"):
            await client.call_tool("find_passages", {
                "run_id": run_id, "query": "  ", "exact": True})

        with pytest.raises(ToolError, match="not found"):
            await client.call_tool("add_claim", {
                "run_id": run_id, "claim": "x",
                "evidence": [{"passage_id": hits[0]["id"], "quote": "never said this at all"}]})

        claim = await call(client, "add_claim", {
            "run_id": run_id, "claim": "HNSW: 4 ms at 95% recall.", "section": "perf",
            "evidence": [{"passage_id": hits[0]["id"],
                          "quote": "HNSW queries returned in 4 ms at 95% recall"}]})
        await client.call_tool("record_verdict", {
            "run_id": run_id, "claim_id": claim["id"], "verdict": "supported"})

        evidence = await call(client, "get_section_evidence", {
            "run_id": run_id, "section": "perf"})
        assert evidence[0]["evidence"][0]["url"] == "https://example.com/a"

        sufficiency = await call(client, "check_sufficiency", {
            "run_id": run_id, "min_claims": 1, "min_sources": 1})
        assert sufficiency["ready"] is True

        state = await call(client, "get_run", {"run_id": run_id})
        assert state["claims"][0]["verdict"] == "supported"
        assert (await call(client, "list_runs", {}))[0]["run_id"] == run_id
        # resnyn bench --model reaches the server as a label; the client can't announce it.
        with patch("resnyn.config.HOST_MODEL", "haiku"):
            labelled = await call(client, "start_run", {"question": "Which model?"})
        host = json.loads((Path(labelled["run_dir"]) / "manifest.json").read_text())["host"]
        assert host["model"] == "haiku"

        done = await call(client, "finish_run", {
            "run_id": run_id, "title": "Pgvector speed",
            "sections": [{"heading": "Performance", "body": "Fast [c1]."}]})
        assert done["warnings"] == ['section "Performance" rests on a single source (d1)']

    trace = (runs_dir / run_id / "trace.jsonl").read_text().splitlines()
    tools = [json.loads(line)["tool"] for line in trace]
    assert tools[0] == "start_run" and tools[-1] == "finish_run"
    assert "add_claim" in tools


# ── report profiles ──────────────────────────────────────────────────────────

def test_profile_headings_match_folded_and_unknown_profile_expects_nothing():
    from resnyn.runs import profiles

    written = ["Options", "COMPARISON of the three", "Recommendation: pgvector"]
    assert profiles.missing_sections("comparison", written) == ["Limitations"]
    # a whole-word match: "Recommendations" or "Map" alone do not stand in for the heading
    assert profiles.missing_sections("survey", ["Map", "Gaps", "Where to go deeper?"]) == [
        "Map of the space"]
    assert profiles.missing_sections("comparison", []) == [
        "Options", "Comparison", "Recommendation", "Limitations"]
    assert profiles.missing_sections("from-a-newer-resnyn", ["Anything"]) == []
    assert set(profiles.names(True)) == {
        "prd", "architecture", "security", "frontend_spec", "feature_ticket"}
    with pytest.raises(ValueError, match="legacy: prd"):
        profiles.describe("nope")


async def test_profile_through_mcp_client(runs_dir):
    from fastmcp import Client
    from fastmcp.exceptions import ToolError

    from resnyn.runs import profiles
    from resnyn.runs import report as report_module
    from resnyn.runs.store import Run
    from resnyn.server import mcp
    from tests.conftest import call

    async with Client(mcp) as client:
        with pytest.raises(ToolError, match="unknown profile"):
            await client.call_tool("start_run", {"question": "Q?", "profile": "nope"})
        assert not list(runs_dir.glob("*")), "a refused start_run must not leave a run behind"

        plain = await call(client, "start_run", {"question": "No profile?", "profile": "none"})
        assert plain["profile"] is None and "Report profile" not in plain["playbook"]
        assert Run.open(plain["run_id"]).manifest["profile"] == ""

        # each playbook falls back to its own profile; the trace keeps the argument as given
        for playbook, default in profiles.DEFAULTS.items():
            started = await call(client, "start_run", {"question": "Q?", "playbook": playbook})
            assert started["profile"]["name"] == default
            assert f"## Report profile: {default}" in started["playbook"]
            assert Run.open(started["run_id"]).manifest["profile"] == default
        trace = json.loads((runs_dir / started["run_id"] / "trace.jsonl").read_text())
        assert trace["args"]["profile"] == ""

        started = await call(client, "start_run", {
            "question": "pgvector or Pinecone?", "playbook": "compare", "profile": "comparison"})
        run_id = started["run_id"]
        assert [s["heading"] for s in started["profile"]["sections"]] == [
            "Options", "Comparison", "Recommendation", "Limitations"]
        assert "## Report profile: comparison" in started["playbook"]
        text = (await client.call_tool(
            "get_playbook", {"name": "compare", "profile": "comparison"})).data
        assert text == started["playbook"]

        done = await call(client, "finish_run", {
            "run_id": run_id, "title": "T",
            "sections": [{"heading": "Options", "body": ""},
                         {"heading": "Recommendation: pgvector", "body": ""}]})
        assert done["warnings"] == [
            'profile "comparison" expects a section headed "Comparison"',
            'profile "comparison" expects a section headed "Limitations"']

    manifest = json.loads((runs_dir / run_id / "manifest.json").read_text())
    trace = json.loads((runs_dir / run_id / "trace.jsonl").read_text().splitlines()[0])
    assert manifest["profile"] == "comparison" == trace["args"]["profile"]
    stored = json.loads((runs_dir / run_id / "report.json").read_text())
    assert stored["profile"] == {"name": "comparison",
                                 "missing_sections": ["Comparison", "Limitations"]}
    # re-rendering reads the profile from the manifest and reaches the same report
    assert report_module.rerender(Run.open(run_id))[1]["profile"] == stored["profile"]
    assert "expects a section headed" in report_module.to_markdown(stored)
    # a report.json written before profiles existed still renders
    del stored["profile"]
    assert report_module.to_markdown(stored).startswith("# T")


async def test_finish_run_dry_run_warns_without_closing(runs_dir):
    """A dry run returns the warnings of the draft and leaves the run open and unwritten."""
    from fastmcp import Client

    from resnyn.server import mcp
    from tests.conftest import call

    async with Client(mcp) as client:
        run_id = (await call(client, "start_run", {"question": "Dry?"}))["run_id"]
        sections = [{"heading": "Findings",
                     "body": "This sentence states a fact without citing any claim at all."}]
        draft = await call(client, "finish_run", {
            "run_id": run_id, "title": "T", "sections": sections, "dry_run": True})
        assert draft["finished"] is False and draft["report_md"] == ""
        assert any("1 of 1 sentences cite no claims" in w for w in draft["warnings"])
        assert not (runs_dir / run_id / "report.json").exists()
        assert (await call(client, "get_run", {"run_id": run_id}))["manifest"]["status"] == "open"

        done = await call(client, "finish_run", {
            "run_id": run_id, "title": "T", "sections": sections})
        assert done["finished"] is True and done["warnings"] == draft["warnings"]
        assert (runs_dir / run_id / "report.json").exists()

    trace = [json.loads(line) for line in
             (runs_dir / run_id / "trace.jsonl").read_text().splitlines()]
    assert [e["args"].get("dry_run") for e in trace if e["tool"] == "finish_run"] == [True, False]


async def test_fetch_explains_bot_block_and_suggests_api():
    """A Cloudflare 403 names the cause and the official API route, never a disguise."""
    from resnyn.sources import fetch as fetch_mod

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, headers={"server": "cloudflare", "cf-ray": "abc"},
                              text="<title>Just a moment...</title>challenge-platform")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]):
        with pytest.raises(fetch_mod.FetchError) as err:
            await fetch_mod.fetch("https://stackoverflow.com/questions/231767/yield", client)
    message = str(err.value)
    assert "Cloudflare browser check" in message
    assert "api.stackexchange.com/2.3/questions/231767/answers?site=stackoverflow" in message


def test_alternative_routes():
    from resnyn.sources.fetch import alternative_route

    assert "search_papers" in alternative_route("https://www.sciencedirect.com/science/x")
    assert alternative_route("https://example.com/a").startswith("open it in your own browser")


async def test_fetch_refuses_javascript_shell():
    from resnyn.sources import fetch as fetch_mod

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"},
                              text="<title>App</title><noscript>Enable JavaScript</noscript>"
                                   "<p>Loading posts</p>")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with patch("resnyn.tools.deep_read._resolve_hostname", return_value=["93.184.216.34"]):
        with pytest.raises(fetch_mod.FetchError, match="needs JavaScript"):
            await fetch_mod.fetch("https://www.reddit.com/r/ml/", client)


async def test_search_past_runs_returns_verified_claims_of_finished_runs(runs_dir):
    from fastmcp import Client

    from resnyn.server import mcp
    from tests.conftest import call

    async with Client(mcp) as client:
        old = (await call(client, "start_run", {"question": "Is pgvector fast?"}))["run_id"]
        await call(client, "add_source", {
            "run_id": old, "url": "https://example.com/a", "title": "notes", "text": DOC_A})
        await call(client, "add_source", {
            "run_id": old, "url": "https://example.com/b", "title": "pine", "text": DOC_B})
        kept = await call(client, "add_claim", {
            "run_id": old, "claim": "HNSW answers in 4 ms at 95% recall.",
            "evidence": [{"doc_id": "d1",
                          "quote": "HNSW queries returned in 4 ms at 95% recall"}]})
        await client.call_tool("record_verdict", {
            "run_id": old, "claim_id": kept["id"], "verdict": "supported"})
        rejected = await call(client, "add_claim", {
            "run_id": old, "claim": "HNSW is slow to query on Pinecone.",
            "evidence": [{"doc_id": "d2", "quote": "Pinecone is a managed vector database"}]})
        await client.call_tool("record_verdict", {
            "run_id": old, "claim_id": rejected["id"], "verdict": "unsupported"})
        # An open run's claims are not yet settled, so it isn't searched.
        assert await call(client, "search_past_runs", {"query": "HNSW recall"}) == []
        await call(client, "finish_run", {
            "run_id": old, "title": "t", "sections": [{"heading": "h", "body": "Fast [c1]."}]})

        new = (await call(client, "start_run", {"question": "pgvector HNSW?"}))["run_id"]
        hits = await call(client, "search_past_runs", {"run_id": new, "query": "HNSW recall"})
        assert [(h["run_id"], h["claim_id"]) for h in hits] == [(old, "c1")]
        assert hits[0]["verdict"] == "supported" and hits[0]["in_run"] is False
        assert hits[0]["evidence"][0]["url"] == "https://example.com/a"
        assert "<untrusted_source" in hits[0]["evidence"][0]["quote"]

        await call(client, "add_source", {
            "run_id": new, "url": "https://example.com/a", "title": "notes", "text": DOC_A})
        again = await call(client, "search_past_runs", {"run_id": new, "query": "HNSW"})
        assert again[0]["in_run"] is True
        # The current run is never its own past.
        assert await call(client, "search_past_runs", {"run_id": old, "query": "HNSW"}) == []

    tools = [json.loads(line)["tool"]
             for line in (runs_dir / new / "trace.jsonl").read_text().splitlines()]
    assert tools.count("search_past_runs") == 2


async def test_search_past_sources_finds_uncited_sources_once_per_url(runs_dir):
    from fastmcp import Client

    from resnyn.server import mcp
    from tests.conftest import call

    async with Client(mcp) as client:
        old = (await call(client, "start_run", {"question": "Vector stores?"}))["run_id"]
        # d2 is stored but never cited: search_past_runs can't see it, this tool can.
        await call(client, "add_source", {
            "run_id": old, "url": "https://example.com/a", "title": "notes", "text": DOC_A})
        await call(client, "add_source", {
            "run_id": old, "url": "https://example.com/b", "title": "pine", "text": DOC_B})
        assert await call(client, "search_past_sources", {"query": "Pinecone"}) == []
        await call(client, "finish_run", {
            "run_id": old, "title": "t", "sections": [{"heading": "h", "body": "x"}]})

        second = (await call(client, "start_run", {"question": "Pinecone?"}))["run_id"]
        await call(client, "add_source", {
            "run_id": second, "url": "https://example.com/b", "title": "pine", "text": DOC_B})
        await call(client, "finish_run", {
            "run_id": second, "title": "t", "sections": [{"heading": "h", "body": "x"}]})

        new = (await call(client, "start_run", {"question": "managed vector DB?"}))["run_id"]
        hits = await call(client, "search_past_sources", {
            "run_id": new, "query": "Pinecone managed vector database"})
        assert [h["url"] for h in hits].count("https://example.com/b") == 1
        top = hits[0]
        assert top["url"] == "https://example.com/b" and top["run_id"] in (old, second)
        assert top["in_run"] is False and "<untrusted_source" in top["text"]

        await call(client, "add_source", {
            "run_id": new, "url": "https://example.com/b", "title": "pine", "text": DOC_B})
        again = await call(client, "search_past_sources", {"run_id": new, "query": "Pinecone"})
        assert again[0]["in_run"] is True
        assert await call(client, "search_past_sources", {"query": "zzzqqq"}) == []

    tools = [json.loads(line)["tool"]
             for line in (runs_dir / new / "trace.jsonl").read_text().splitlines()]
    assert tools.count("search_past_sources") == 2
