"""Tests for `resnyn replay`: a run's trace re-driven offline must rebuild the same ledger."""

import json
import sys

import pytest

from resnyn import cli
from resnyn.runs import store
from resnyn.runs.replay import replay
from resnyn.sources import cache
from tests.test_runs import DOC_A, DOC_B

URL = "https://public.example/pgvector?token=secret"
HTML = ("<title>Pgvector</title><meta name='citation_doi' content='10.1000/PGV.42'>" + "".join(f"<p>{p}</p>" for p in DOC_A.split("\n\n"))).encode()


@pytest.fixture(autouse=True)
def _stdlib_extractor(monkeypatch):
    """Hide trafilatura: the expected differences assume the stdlib extractor read the page."""
    monkeypatch.setitem(sys.modules, "trafilatura", None)


@pytest.fixture
async def run(tmp_path):
    """A finished run made through the MCP tools: a cached fetch, host text and a local file."""
    from fastmcp import Client

    from resnyn.server import mcp

    store._open_runs.clear()
    cache.store(URL, "https://public.example/pgvector", HTML, "text/html", "utf-8")
    notes = tmp_path / "notes.md"
    notes.write_text("# Local notes\n\nOur own load test saw 9 ms at one million vectors.")
    async with Client(mcp) as client:
        async def tool(name: str, **args):
            return (await client.call_tool(name, args)).structured_content

        run_id = (await tool("start_run", question="Is pgvector fast?",
                             constraints=["2024 or later"]))["run_id"]
        await tool("set_outline", run_id=run_id, sections=[{"id": "s1", "heading": "Speed"}])
        await tool("fetch", run_id=run_id, url=URL)
        await tool("add_source", run_id=run_id, url="https://example.com/b", title="Pinecone",
                   text=DOC_B, published="2025-01-02")
        await tool("add_files", run_id=run_id, path=str(notes))
        await tool("find_passages", run_id=run_id, query="HNSW recall")
        await tool("add_claim", run_id=run_id, claim="HNSW answers in 4 ms.", section="s1",
                   stance="for", evidence=[
                       {"doc_id": "d1", "quote": "HNSW queries returned in 4 ms at 95% recall"}])
        await tool("add_claim", run_id=run_id, claim="Pinecone is managed.", verifiable=False,
                   contradicts=["c1"], evidence=[
                       {"doc_id": "d2", "quote": "pinecone is a managed vector database"}])
        await tool("record_verdict", run_id=run_id, claim_id="c1", verdict="supported",
                   note="stated directly")
        await tool("add_open_question", run_id=run_id, question="Cost?", reason="no numbers")
        await tool("finish_run", run_id=run_id, title="Speed",
                   sections=[{"heading": "Speed", "body": "It is fast [c1]."}])
    return store.Run.open(run_id)


def _files(run: store.Run) -> dict[str, bytes]:
    """Every file of a run directory, to show that replay leaves it alone."""
    return {str(p.relative_to(run.path)): p.read_bytes()
            for p in sorted(run.path.rglob("*")) if p.is_file()}


async def test_replay_rebuilds_an_identical_ledger_without_touching_the_run(run, capsys):
    before = _files(run)
    assert [d["origin"] for d in run.ledger["documents"]] == ["fetch", "host", "local"]
    assert run.ledger["documents"][0]["doi"] == "10.1000/PGV.42"
    assert "doi" not in run.ledger["documents"][1]
    assert cli.main(["replay", run.id]) == 0
    out = capsys.readouterr().out
    assert "Replayed 8 of 8 recorded calls" in out and "matches the run" in out
    assert _files(run) == before
    assert store.count_runs() == 1 and store.Run.open(run.id) is run


async def test_replay_reports_a_changed_cached_page(run, capsys):
    cache.store(URL, "https://public.example/pgvector",
                b"<title>Pgvector</title><p>The page was rewritten and says nothing now.</p>",
                "text/html", "utf-8")
    assert cli.main(["replay", run.id, "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["identical"] is False and (result["calls"], result["recorded"]) == (4, 8)
    assert [d.split(":")[0] for d in result["differences"]] == [
        "d1 chars", "d1 sha256", "d1 body_sha256", "d1 passage offsets differ"]
    assert len(result["problems"]) == 1
    assert "call 7 (add_claim)" in result["problems"][0]
    assert "quote not found" in result["problems"][0]


async def test_replay_reports_a_page_missing_from_the_cache(run, capsys):
    cache._entry_path(URL).unlink()
    assert cli.main(["replay", run.id]) == 1
    out = capsys.readouterr().out
    assert "Replayed 1 of 8 recorded calls" in out
    assert "stopped at call 3 (fetch): the URL is not in the fetch cache" in out
    assert "differs" not in out and "does not match the run" in out


def _rewrite_trace(run: store.Run, edit) -> None:
    """Apply `edit` to the parsed trace entries and write them back with a torn last line."""
    entries = run.trace_entries()
    edit(entries)
    (run.path / "trace.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + '\n{"torn')


async def test_replay_stops_at_arguments_an_older_trace_shortened(run):
    def shorten(entries):
        next(e for e in entries if e["tool"] == "add_open_question")["args"]["reason"] = (
            "no numbers… [900 chars]")

    _rewrite_trace(run, shorten)
    result = replay(run)
    assert (result["calls"], result["recorded"]) == (7, 8)
    assert result["problems"] == [
        "call 10 (add_open_question): its arguments were shortened by an older resnyn"]
    assert result["differences"] == [] and result["identical"] is False


async def test_replay_reports_malformed_entries_and_real_differences(run):
    _rewrite_trace(run, lambda entries: entries.append({"tool": "record_verdict", "args": {}}))
    result = replay(run)
    assert "call 12 (record_verdict): malformed trace entry" in result["problems"][0]

    def flip(entries):
        entries.pop()
        next(e for e in entries if e["tool"] == "record_verdict")["args"]["verdict"] = "partial"

    _rewrite_trace(run, flip)
    result = replay(run)
    assert result["problems"] == [] and result["identical"] is False
    assert result["differences"] == ["c1 verdict: run supported, replay partial"]


def test_trace_keeps_arguments_in_full(tmp_path):
    store._open_runs.clear()
    run = store.Run.create("q?", "iterative")
    run.trace("add_claim", {"claim": "x" * 900}, {"text": "y" * 900}, 0.0)
    entry = run.trace_entries()[0]
    assert entry["args"]["claim"] == "x" * 900 and entry["result"]["text"].endswith("[900 chars]")
