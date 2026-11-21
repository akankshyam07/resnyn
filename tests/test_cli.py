"""Tests for the resnyn command: inspect, render and doctor read runs without changing them."""

import json
from unittest.mock import patch

import pytest

from resnyn import cli
from resnyn.runs import report, store
from tests.test_runs import DOC_A, DOC_B


@pytest.fixture
def finished_run(tmp_path):
    """A finished run with two sources, a supported and a partial claim, and a trace."""
    store._open_runs.clear()
    run = store.Run.create("pgvector or Pinecone?", "compare", ["2024 or later"])
    run.set_outline([{"id": "s1", "heading": "Performance"}])
    a = run.add_document("https://example.com/a", "Pgvector \x1b[31mnotes", DOC_A, origin="fetch")
    run.add_document("https://example.com/b", "Pinecone notes", DOC_B, origin="host")
    c1 = run.add_claim("HNSW hits 4 ms.", [
        {"doc_id": a["id"], "quote": "HNSW queries returned in 4 ms at 95% recall"}], "s1")
    run.record_verdict(c1["id"], "supported", "stated directly")
    c2 = run.add_claim("IVFFlat suits write-heavy loads.", [
        {"doc_id": a["id"], "quote": "IVFFlat was faster to build but slower to query"}], "s1")
    run.record_verdict(c2["id"], "partial", "inferred from build time")
    run.add_open_question("Cost at 100M vectors?", "no public numbers")
    run.trace("fetch", {"url": "https://example.com/a"}, {}, 0.0)
    report.render(run, "Pgvector vs Pinecone",
                  [{"heading": "Performance", "body": "HNSW is fast [c1]."}], "Use pgvector [c1].")
    with (run.path / "trace.jsonl").open("a") as fh:
        fh.write('{"tool": "torn')  # a crash mid-write must not break inspect
    return run


def test_inspect_lists_runs(finished_run, capsys):
    assert cli.main(["inspect"]) == 0
    out = capsys.readouterr().out
    assert finished_run.id in out and "[finished]" in out and "pgvector or Pinecone?" in out


def test_inspect_lists_no_runs(capsys):
    assert cli.main(["inspect"]) == 0
    assert "no runs in" in capsys.readouterr().out


def test_inspect_shows_run_and_strips_terminal_escapes(finished_run, capsys):
    assert cli.main(["inspect", finished_run.id]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out and "Pgvector [31mnotes" in out
    assert "Sources (2; 1 uncited, 1 domains)" in out
    assert "d2   host   Pinecone notes — https://example.com/b  [uncited]" in out
    assert "1/2 supported, 1 sources (missing: 1/2 supported claims" in out
    assert "1 supported, 1 partial, 0 unsupported, 0 unjudged; support rate 50%" in out
    assert "note: inferred from build time" in out
    assert "Cost at 100M vectors?" in out
    assert "Trace: 1 tool calls" in out and "(fetch 1)" in out


def test_inspect_filters_by_verdict_and_emits_json(finished_run, capsys):
    assert cli.main(["inspect", finished_run.id, "--verdict", "partial", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [c["id"] for c in data["claims"]] == ["c2"]
    assert data["trace"] == {"calls": 1, "ms": data["trace"]["ms"], "by_tool": {"fetch": 1}}
    assert data["stats"]["claims_partial"] == 1 and data["manifest"]["status"] == "finished"


def test_render_reproduces_the_stored_report_without_touching_the_run(finished_run, capsys):
    stored = (finished_run.path / "report.md").read_text()
    trace = (finished_run.path / "trace.jsonl").read_text()
    assert cli.main(["render", finished_run.id]) == 0
    assert capsys.readouterr().out == stored
    assert cli.main(["render", finished_run.id, "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(
        (finished_run.path / "report.json").read_text())
    assert (finished_run.path / "trace.jsonl").read_text() == trace


def test_render_writes_output_but_never_into_the_run(finished_run, tmp_path, capsys):
    target = tmp_path / "out.md"
    assert cli.main(["render", finished_run.id, "-o", str(target)]) == 0
    assert target.read_text() == (finished_run.path / "report.md").read_text()
    assert cli.main(["render", finished_run.id, "-o", str(finished_run.path / "report.md")]) == 2
    assert "immutable" in capsys.readouterr().err


def test_render_writes_a_word_file_from_the_report(finished_run, tmp_path, capsys):
    docx = pytest.importorskip("docx")
    assert cli.main(["render", finished_run.id, "--format", "docx"]) == 2
    assert "needs --output" in capsys.readouterr().err
    target = tmp_path / "out.docx"
    assert cli.main(["render", finished_run.id, "--format", "docx", "-o", str(target)]) == 0
    lines = [p.text for p in docx.Document(str(target)).paragraphs]
    assert lines[0] == "Pgvector vs Pinecone" and "HNSW is fast [1]." in lines
    # the escape character in the source title is dropped: XML cannot hold it
    assert "d1: [Pgvector [31mnotes](https://example.com/a) (fetched by resnyn; cited by 1 claim)" in lines
    assert any(line.startswith("[1] *supported* · “HNSW queries returned") for line in lines)
    with patch.dict("sys.modules", {"docx": None}):
        assert cli.main(["render", finished_run.id, "--format", "docx", "-o", str(target)]) == 2
    assert "resnyn[docx]" in capsys.readouterr().err


def test_render_and_inspect_report_errors(capsys):
    store._open_runs.clear()
    open_run = store.Run.create("unfinished?", "iterative")
    assert cli.main(["render", open_run.id]) == 2
    assert "finish_run" in capsys.readouterr().err
    assert cli.main(["inspect", "no-such-run"]) == 2
    assert "no run named" in capsys.readouterr().err


def test_doctor_exit_status_follows_ready(capsys):
    result = {"checks": {"runs_dir": "error: read-only"}, "extras": {"pdf": True}, "ready": False}
    with patch("resnyn.server.doctor", return_value=result):
        assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "runs_dir     error: read-only" in out and "extras       pdf" in out and "not ready" in out
    with patch("resnyn.server.doctor", return_value={**result, "ready": True}):
        assert cli.main(["doctor", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ready"] is True
