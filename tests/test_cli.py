"""Tests for the resnyn command: inspect, render and doctor read runs without changing them."""

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from resnyn import cli
from resnyn.runs import metrics, report, store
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


def test_render_html_escapes_third_party_text_and_links_citations(finished_run, capsys):
    stored = json.loads((finished_run.path / "report.json").read_text())
    stored["sources"][0].update(title="<script>alert(1)</script>", url="javascript:alert(1)")
    stored["sections"][0]["body"] = (
        "HNSW is fast [c1].\n\n| index | p95 |\n|---|---|\n| HNSW | 4 ms [c1] |\n\n"
        "```\nSET <x> = 1;\n```\n\n1. first\n2. see [the docs](https://example.com/?a=1&b=2)")
    page = report.to_html(stored)
    assert "<script" not in page and "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "href=\"javascript" not in page  # only http(s) URLs become links
    assert "default-src 'none'" in page and "<h1>Pgvector vs Pinecone</h1>" in page
    assert 'HNSW is fast <sup><a href="#fn1">1</a></sup>.' in page
    assert "<tr><th>index</th><th>p95</th></tr>" in page and "<td>HNSW</td>" in page
    assert "<pre>SET &lt;x&gt; = 1;</pre>" in page
    assert '<ol><li>first</li><li>see <a href="https://example.com/?a=1&amp;b=2">the docs</a>' in page
    assert '<p class="fn" id="fn1"><sup>1</sup> <em>supported</em> · “HNSW queries' in page

    assert cli.main(["render", finished_run.id, "--format", "html"]) == 0
    out = capsys.readouterr().out
    # the escape character in the stored source title is dropped
    assert "\x1b" not in out and '<a href="https://example.com/a">' in out
    assert "<strong>Question:</strong> pgvector or Pinecone?<br>" in out


def test_render_prints_a_pdf_with_a_headless_browser(finished_run, tmp_path, capsys):
    target = tmp_path / "out.pdf"
    assert cli.main(["render", finished_run.id, "--format", "pdf"]) == 2
    assert "needs --output" in capsys.readouterr().err
    with patch("resnyn.runs.report.shutil.which", return_value=None):
        assert cli.main(["render", finished_run.id, "--format", "pdf", "-o", str(target)]) == 2
    assert "--format html" in capsys.readouterr().err and not target.exists()

    def fake_browser(command, **kwargs):
        """Stands in for Chrome: checks the page it was given, writes the PDF it was asked for."""
        page = Path(command[-1].removeprefix("file://"))
        assert "<h1>Pgvector vs Pinecone</h1>" in page.read_text()
        assert any(arg.startswith("--user-data-dir=") for arg in command)
        printed = next(arg for arg in command if arg.startswith("--print-to-pdf="))
        Path(printed.split("=", 1)[1]).write_bytes(b"%PDF-1.4 fake")

    with (patch("resnyn.runs.report.shutil.which", return_value="/usr/bin/chromium"),
          patch("resnyn.runs.report.subprocess.run", side_effect=fake_browser) as run_browser):
        assert cli.main(["render", finished_run.id, "--format", "pdf", "-o", str(target)]) == 0
        assert target.read_bytes() == b"%PDF-1.4 fake" and run_browser.call_count == 1
        run_browser.side_effect = None  # a browser that exits cleanly without printing
        assert cli.main(["render", finished_run.id, "--format", "pdf",
                         "-o", str(tmp_path / "none.pdf")]) == 2
    assert "wrote no PDF" in capsys.readouterr().err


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


def test_eval_scores_a_run_from_its_ledger_and_task(finished_run, tmp_path, capsys):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(
        json.dumps({"id": "vec", "question": "  PGVECTOR or pinecone? ",
                    "reference_answer": "use PGVECTOR",
                    "gold_sources": ["http://www.example.com/a/", "https://example.com/zzz"]})
        + "\n\n" + json.dumps({"question": "never researched"}) + "\n")
    before = sorted(p.name for p in finished_run.path.iterdir())
    assert cli.main(["eval", "--tasks", str(tasks), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["tasks_without_run"] == ["t3"]
    (score,) = result["runs"]
    checked, verdicts = score["checked"], score["self_reported"]
    assert score["task"] == "vec" and score["playbook"] == "compare"
    assert (checked["claims"], checked["quotes"], checked["quote_validity"]) == (2, 2, 1.0)
    assert checked["uncited_sentences"] == 0 and checked["single_source_sections"] == 1
    assert (checked["cited_fetched"], checked["cited_host_supplied"]) == (1, 0)
    assert (checked["gold_sources_stored"], checked["gold_sources_cited"]) == (0.5, 0.5)
    assert checked["answer_found"] is True and checked["tool_calls"] == 1
    assert checked["answer_quoted"] is False  # stated in the prose, in no cited quote
    assert (verdicts["supported"], verdicts["partial"], verdicts["unjudged"]) == (0.5, 0.5, 0.0)
    assert verdicts["any_unsupported"] is False
    assert checked["missing_profile_sections"] is None
    assert result["by_playbook"]["compare"]["checked"]["answer_found"] == 1.0
    assert sorted(p.name for p in finished_run.path.iterdir()) == before


def test_eval_finds_the_answer_in_a_cited_quote(finished_run):
    checked = metrics.score(finished_run, {"reference_answer": "4  MS"})["checked"]
    assert checked["answer_found"] is False and checked["answer_quoted"] is True
    # c2's quote names IVFFlat, but the report cites only c1.
    assert metrics.score(finished_run, {"reference_answer": "IVFFlat"})["checked"][
        "answer_quoted"] is False
    assert metrics.score(finished_run)["checked"]["answer_quoted"] is None


def test_eval_flags_a_query_that_named_the_answer_before_any_source_held_it(tmp_path):
    store._open_runs.clear()
    run = store.Run.create("Which index answers fastest?", "compare", [])
    run.add_document("https://example.com/b", "Pinecone notes", DOC_B, origin="fetch")
    run.trace("fetch", {"url": "https://example.com/b"}, {"doc_id": "d1"}, 0.0)
    run.trace("find_passages", {"query": "hnsw latency", "doc_ids": None}, [], 0.0)
    a = run.add_document("https://example.com/a", "Pgvector notes", DOC_A, origin="fetch")
    run.trace("fetch", {"url": "https://example.com/a"}, {"doc_id": a["id"]}, 0.0)
    assert metrics.score(run, {"reference_answer": "HNSW"})["checked"][
        "answer_queried_first"] is True
    # Asked for again only once d2, which holds it, was stored: a check, not a guess.
    run.trace("find_passages", {"query": "ivfflat build", "doc_ids": None}, [], 0.0)
    assert metrics.score(run, {"reference_answer": "IVFFlat"})["checked"][
        "answer_queried_first"] is False
    assert metrics.score(run, {"reference_answer": "index"})["checked"][
        "answer_queried_first"] is None  # the question already names it
    assert metrics.score(run)["checked"]["answer_queried_first"] is None


def test_eval_counts_contradictions_the_report_cites_both_sides_of(finished_run):
    claims = [{"id": "c1", "contradicts": []}, {"id": "c2", "contradicts": ["c1"]},
              {"id": "c3", "contradicts": ["c1"]}, {"id": "c4", "contradicts": []}]

    def cites(*ids):
        return {"cited_claims": [{"id": i} for i in ids]}

    assert metrics._both_sides_cited(claims, cites("c1", "c2")) == 0.5  # c1-c3 one-sided
    assert metrics._both_sides_cited(claims, cites("c1", "c2", "c3")) == 1.0
    assert metrics._both_sides_cited(claims, cites("c4")) is None  # no conflict in view
    assert metrics._both_sides_cited(claims, None) is None  # not finished
    assert metrics.score(finished_run)["checked"]["contradictions_both_cited"] is None


def test_eval_counts_headings_the_profile_expects_but_the_report_lacks(capsys):
    store._open_runs.clear()
    run = store.Run.create("pgvector or Pinecone?", "compare", profile="comparison")
    report.render(run, "Pgvector vs Pinecone", [
        {"heading": "Options", "body": "Two."},
        {"heading": "Recommendation: pgvector", "body": "Use it."}], "Use pgvector.")
    assert cli.main(["eval", run.id, "--json"]) == 0
    (score,) = json.loads(capsys.readouterr().out)["runs"]
    assert score["checked"]["missing_profile_sections"] == 2


def test_eval_prints_markdown_and_notices_a_changed_source(finished_run, capsys):
    store._open_runs.clear()
    open_run = store.Run.create("unfinished | question?", "iterative")
    (finished_run.path / "documents" / "d1.txt").write_text("rewritten after the run")
    assert cli.main(["eval", finished_run.id, open_run.id]) == 0
    out = capsys.readouterr().out
    assert "# resnyn eval: 2 runs" in out
    assert "| metric | compare (1) | iterative (1) |" in out
    assert "| quote_validity | 0 | n/a |" in out and "| single_source_sections | 1 | n/a |" in out
    assert "## Self-reported by the host" in out and "not a score" in out
    assert f"| {open_run.id} | iterative | - | open | - | n/a | n/a | n/a | n/a | n/a |" in out
    assert "0 of 2 questions have a run in every playbook column" in out


def test_eval_compares_hosts_side_by_side(finished_run, capsys):
    """Grouped by the client in the manifest, plus the model the runner recorded."""
    store._open_runs.clear()
    hosts = [{"name": "claude-code", "version": "2.1", "model": "haiku"},
             {"name": "codex|mcp\x1b[2J", "version": "0.9"}]
    for host in hosts:
        run = store.Run.create(" PGVECTOR or pinecone? ", "compare", host=host)
        report.render(run, "t", [{"heading": "h", "body": "b"}], "s")
    assert cli.main(["eval", "--by", "host"]) == 0
    out = capsys.readouterr().out
    # The fixture's run has no client on record; an older manifest has no "host" key at all.
    assert "| metric | - (1) | claude-code (haiku) (1) | codex\\|mcp [2J (1) |" in out
    assert "Means per host." in out and "\x1b" not in out
    assert "1 of 1 questions have a run in every host column" in out
    assert f"| {finished_run.id} | compare | - | finished | - | 1 |" in out

    manifest = finished_run.path / "manifest.json"
    data = json.loads(manifest.read_text())
    del data["host"]
    manifest.write_text(json.dumps(data))
    store._open_runs.clear()
    assert cli.main(["eval", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert set(result["by_host"]) == {"-", "claude-code (haiku)", "codex|mcp\x1b[2J"}
    assert result["by_host"]["-"]["checked"]["claims"] == 2.0
    assert set(result["by_playbook"]) == {"compare"}


def test_eval_pairs_hosts_on_the_questions_they_share(finished_run, capsys):
    """Paired means leave out a question one host never ran and count a repeated one once."""
    store._open_runs.clear()
    codex = {"name": "codex", "version": "0.9"}
    empty = store.Run.create(" PGVECTOR or pinecone? ", "compare", host=codex)
    repeat = store.Run.create("pgvector or Pinecone?", "compare", host=codex)
    doc = repeat.add_document("https://example.com/a", "Pgvector notes", DOC_A, origin="fetch")
    for n in range(4):
        repeat.add_claim(f"HNSW hits 4 ms ({n}).", [
            {"doc_id": doc["id"], "quote": "HNSW queries returned in 4 ms at 95% recall"}])
    store.Run.create("a question only one host ran", "compare")

    assert cli.main(["eval", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["by_host"]["-"]["checked"]["claims"] == 1.0  # 2 claims and 0, two questions
    pairs = result["paired_by_host"]
    (question,) = pairs["questions"]
    assert question["runs"]["-"] == [finished_run.id]
    assert sorted(question["runs"]["codex"]) == sorted([empty.id, repeat.id])
    assert pairs["means"]["-"]["runs"] == 1 and pairs["means"]["-"]["checked"]["claims"] == 2.0
    assert pairs["means"]["codex"]["runs"] == 2
    assert pairs["means"]["codex"]["checked"]["claims"] == 2.0  # (0 + 4) / 2, one question
    # Every run is the same playbook, so there is one column and every question is shared.
    assert len(result["paired_by_playbook"]["questions"]) == 2

    assert cli.main(["eval", "--by", "host"]) == 0
    out = capsys.readouterr().out
    assert "1 of 2 questions have a run in every host column" in out
    assert "## Checked by resnyn, shared questions only" in out
    assert "over the 1 question every column answered" in out
    assert "| metric | - (1) | codex (2) |" in out and "| claims | 2 | 2 |" in out


def test_eval_says_whether_every_run_of_a_question_found_the_answer(
        finished_run, tmp_path, capsys):
    """pass@k beside pass^k: some run answered vs every run answered."""
    store._open_runs.clear()
    for body in ("use pgvector [c1]", "pinecone, maybe"):
        run = store.Run.create("pgvector or Pinecone?", "compare")
        report.render(run, "t", [{"heading": "h", "body": body}], "s")
    store.Run.create("an open run is not scored for answers", "compare")
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"question": "pgvector or pinecone?",
                                 "reference_answer": "use pgvector"}) + "\n")

    assert cli.main(["eval", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["repeated_by_playbook"] == {}  # no task, so no reference answer
    assert cli.main(["eval", "--tasks", str(tasks), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    # The fixture's run and the first new one answer; the second does not.
    assert result["repeated_by_playbook"] == {"compare": {
        "questions": 1, "runs": 3, "answer_found_any_run": 1.0,
        "answer_found_every_run": 0.0, "answer_quoted_every_run": 0.0,
        "k": 3, "answer_pass_at_k": 1.0, "answer_pass_at_k_se": None,
        "answer_pass_hat_k": 0.0, "answer_pass_hat_k_se": None,
        "cited_source_overlap": 0.0}}
    assert result["repeated_by_host"].keys() == {"-"}

    assert cli.main(["eval", "--tasks", str(tasks)]) == 0
    out = capsys.readouterr().out
    assert "## Repeated questions" in out and "| metric | compare |" in out
    assert "| answer_found_every_run | 0 |" in out


def test_repeated_estimates_pass_at_k_at_one_k_for_every_column():
    """k is the fewest runs any repeated question has, shared by every column."""
    def score(group, question, found):
        return {"question": question, "playbook": group,
                "checked": {"answer_found": found, "answer_quoted": False}}

    scores = [score("a", "q", f) for f in (True, True, False, True)]
    scores += [score("b", "q", f) for f in (True, False)]
    scores += [score("c", "q", True)]  # run once: left out, and does not set k
    result = metrics.repeated(scores, "playbook")
    assert result.keys() == {"a", "b"}
    # a: 3 of 4 runs answered, so pass^2 = C(3,2)/C(4,2) = 0.5 while every-run is 0.
    assert result["a"]["k"] == result["b"]["k"] == 2
    assert result["a"]["answer_found_every_run"] == 0.0
    assert (result["a"]["answer_pass_at_k"], result["a"]["answer_pass_hat_k"]) == (1.0, 0.5)
    assert (result["b"]["answer_pass_at_k"], result["b"]["answer_pass_hat_k"]) == (1.0, 0.0)
    assert result["a"]["answer_pass_hat_k_se"] is None  # one question: no error bar


def test_repeated_gives_standard_errors_over_questions():
    """pass^k per question is 1 and 0, so the mean is 0.5 with error 0.5 (stdev 0.707 / sqrt 2)."""
    scores = [{"question": q, "playbook": "a", "checked": {"answer_found": f, "answer_quoted": False}}
              for q, f in (("q1", True), ("q1", True), ("q2", False), ("q2", False))]
    result = metrics.repeated(scores, "playbook")["a"]
    assert (result["answer_pass_hat_k"], result["answer_pass_hat_k_se"]) == (0.5, 0.5)
    assert (result["answer_pass_at_k"], result["answer_pass_at_k_se"]) == (0.5, 0.5)


def test_repeated_measures_cited_source_overlap_per_question():
    """Pairwise Jaccard per question, averaged; a pair citing nothing on both sides is skipped."""
    def score(question, sources):
        return {"question": question, "playbook": "a", "cited_sources": sources,
                "checked": {"answer_found": True, "answer_quoted": False}}

    scores = [score("q1", ["arxiv:1", "doi:10.1/x"]), score("q1", ["arxiv:1"]),
              score("q1", ["arxiv:1", "example.com/a"])]  # pairs: 1/2, 1/3, 1/2
    scores += [score("q2", []), score("q2", []), score("q2", ["example.com/b"])]  # 0, 0
    result = metrics.repeated(scores, "playbook")["a"]
    assert result["cited_source_overlap"] == round((0.444 + 0.0) / 2, 3)
    assert metrics.repeated([score("q", []), score("q", [])], "playbook")["a"][
        "cited_source_overlap"] is None


def test_eval_reports_bad_task_files_and_empty_selections(tmp_path, capsys):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('{"question": ""}\n')
    assert cli.main(["eval", "--tasks", str(tasks)]) == 2
    assert "tasks.jsonl:1" in capsys.readouterr().err
    assert cli.main(["eval"]) == 2
    assert "no runs to score" in capsys.readouterr().err


def test_bench_drives_the_host_per_task_and_scores_its_runs(tmp_path, capsys):
    from resnyn.runs import runner

    store._open_runs.clear()
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"id": "a", "question": "Is HNSW fast?",
                                 "reference_answer": "secret", "gold_sources": ["https://g.example"]})
                     + "\n" + json.dumps({"id": "b", "question": "never started"}) + "\n")
    seen = []

    def agent(argv, stdin, cwd, timeout):
        """Stand in for the agent: start (and finish) a run for the first task only."""
        seen.append((argv, stdin, list(Path(cwd).iterdir()), timeout))
        if "Is HNSW fast?" in stdin:
            run = store.Run.create(" is hnsw FAST? ", "survey")
            report.render(run, "t", [{"heading": "h", "body": "b"}], "s")
            return 0, "done"
        return 3, "not signed in\x1b[2J"

    with patch("resnyn.runs.runner._spawn", side_effect=agent):
        assert cli.main(["bench", "--tasks", str(tasks), "--playbook", "survey",
                         "--model", "haiku", "--timeout", "60"]) == 1
    captured = capsys.readouterr()
    assert "| metric | survey (1) |" in captured.out and "| a |" in captured.out
    assert "[finished]" in captured.err and "no run  [no run]" in captured.err
    assert "not signed in" in captured.err and "\x1b" not in captured.err

    argv, prompt, cwd_files, timeout = seen[0]
    assert argv[:2] == ["claude", "-p"] and argv[-2:] == ["--model", "haiku"]
    assert "--strict-mcp-config" in argv and timeout == 60 and cwd_files == []
    server = json.loads(argv[argv.index("--mcp-config") + 1])["mcpServers"]["resnyn"]
    assert server["args"] == ["-m", "resnyn"]
    assert server["env"]["RESNYN_RUNS_DIR"] == str(store.runs_dir().resolve())
    assert server["env"]["RESNYN_HOST_MODEL"] == "haiku"
    assert "RESNYN_HOST_MODEL" not in runner.command("claude")[3]
    assert argv[argv.index("--allowedTools") + 1] == "mcp__resnyn,WebSearch,WebFetch"
    # Only the question reaches the agent; the answer key stays with the scorer.
    assert 'playbook "survey"' in prompt and "Is HNSW fast?" in prompt
    assert "secret" not in prompt and "g.example" not in prompt



def test_bench_repeat_runs_the_task_set_again(tmp_path, capsys):
    store._open_runs.clear()
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"question": "Is HNSW fast?", "reference_answer": "yes"}) + "\n")

    def agent(argv, stdin, cwd, timeout):
        """Stand in for the agent: each call leaves its own finished run."""
        run = store.Run.create("Is HNSW fast?", "survey")
        report.render(run, "t", [{"heading": "h", "body": "yes"}], "s")
        return 0, "done"

    with patch("resnyn.runs.runner._spawn", side_effect=agent) as spawn:
        assert cli.main(["bench", "--tasks", str(tasks), "--playbook", "survey",
                         "--repeat", "3", "--json"]) == 0
    assert spawn.call_count == 3
    result = json.loads(capsys.readouterr().out)
    assert len({r["run_id"] for r in result["tasks"]}) == 3

def test_bench_json_codex_command_and_failures(tmp_path, capsys):
    from resnyn.runs import runner

    store._open_runs.clear()
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('{"question": "slow one"}\n')
    argv = runner.command("codex", "o9")
    assert argv[:2] == ["codex", "exec"] and argv[-3:] == ["--model", "o9", "-"]
    assert 'mcp_servers.resnyn.args=["-m", "resnyn"]' in argv
    assert any(a.startswith("mcp_servers.resnyn.env={RESNYN_RUNS_DIR = \"/") for a in argv)

    with patch("resnyn.runs.runner._spawn",
               side_effect=subprocess.TimeoutExpired("codex", 5)):
        assert cli.main(["bench", "--tasks", str(tasks), "--host", "codex", "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["host"] == "codex" and result["runs"] == []
    assert result["tasks"][0]["exit"] is None and "timed out" in result["tasks"][0]["error"]

    with patch("resnyn.runs.runner.subprocess.Popen", side_effect=FileNotFoundError("codex")):
        assert cli.main(["bench", "--tasks", str(tasks), "--host", "codex"]) == 2
    assert "codex is not on PATH" in capsys.readouterr().err
    assert cli.main(["bench", "--tasks", str(tasks), "--playbook", "nope"]) == 2


def test_bench_timeout_kills_the_agent_and_what_it_started(tmp_path):
    import sys
    import time

    from resnyn.runs import runner

    assert runner._spawn([sys.executable, "-c", "import sys; print(sys.stdin.read()); sys.exit(4)"],
                         "hello", str(tmp_path), 30) == (4, "hello\n")
    # The child of the agent inherits its output pipes, as an MCP server would.
    agent = ("import subprocess, sys, time; "
             "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
             "time.sleep(30)")
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        runner._spawn([sys.executable, "-c", agent], "", str(tmp_path), 1)
    assert time.monotonic() - started < 15


def test_notion_blocks_keep_the_report_within_notion_limits(finished_run):
    stored = json.loads((finished_run.path / "report.json").read_text())
    stored["sources"][0].update(url="javascript:alert(1)")
    stored["sections"][0]["body"] = (
        "HNSW is **fast** [c1].\n\n| index | p95 |\n|---|---|\n| HNSW | 4 ms [c1] |\n| IVF |\n\n"
        "```\nSET *x* = 1;\n```\n\n1. first\n2. see [the docs](https://example.com/?a=1&b=2)\n\n"
        "#### Deep heading\n\n" + "long " * 500)
    blocks = report.to_notion_blocks(stored)

    def plain(block):
        """The text of a block, annotations dropped."""
        return "".join(item["text"]["content"] for item in block[block["type"]]["rich_text"])

    kinds = [b["type"] for b in blocks]
    assert "heading_1" not in kinds  # the title is the page's title, not a block
    assert {"heading_2", "heading_3", "paragraph", "table", "code", "numbered_list_item",
            "bulleted_list_item"} <= set(kinds)
    texts = [plain(b) for b in blocks if b["type"] != "table"]
    assert "HNSW is fast [1]." in texts and "Deep heading" in texts
    assert texts[0].startswith(  # hard breaks kept
        "Question: pgvector or Pinecone?\nConstraints: 2024 or later\nRun: ")
    bold = next(b for b in blocks if b["type"] == "paragraph" and plain(b).startswith("HNSW is"))
    assert {"type": "text", "text": {"content": "fast"}, "annotations": {"bold": True}} \
        in bold["paragraph"]["rich_text"]
    code = next(b for b in blocks if b["type"] == "code")
    assert plain(code) == "SET *x* = 1;" and "annotations" not in code["code"]["rich_text"][0]
    table = next(b for b in blocks if b["type"] == "table")["table"]
    assert table["table_width"] == 2 and table["has_column_header"]
    cells = [["".join(item["text"]["content"] for item in cell)
              for cell in row["table_row"]["cells"]] for row in table["children"]]
    assert cells == [["index", "p95"], ["HNSW", "4 ms [1]"], ["IVF", ""]]  # short row padded
    items = [item for b in blocks if b["type"] != "table"
             for item in b[b["type"]]["rich_text"]]
    links = [item["text"]["link"]["url"] for item in items if "link" in item["text"]]
    assert "https://example.com/?a=1&b=2" in links
    assert all(link.startswith("https://") for link in links)  # javascript: stays text
    assert all(len(item["text"]["content"]) <= 2000 for item in items)
    assert sum(plain(b).count("long") for b in blocks if b["type"] == "paragraph") == 500
    assert "\x1b" not in json.dumps(blocks) and "\\u001b" not in json.dumps(blocks)
    footnote = next(t for t in texts if t.startswith("[1] supported"))
    assert "“HNSW queries returned in 4 ms at 95% recall”" in footnote


def test_render_notion_creates_a_page_in_batches(finished_run, monkeypatch, capsys):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    parent = "0123456789abcdef0123456789abcdef"
    monkeypatch.setattr(cli.config, "NOTION_API_KEY", "")  # whatever the developer's .env holds
    monkeypatch.setattr(cli.config, "NOTION_PARENT_ID", "")
    assert cli.main(["render", finished_run.id, "--format", "notion"]) == 2
    assert "NOTION_API_KEY" in capsys.readouterr().err
    monkeypatch.setattr(cli.config, "NOTION_API_KEY", "secret-token")
    assert cli.main(["render", finished_run.id, "--format", "notion"]) == 2
    assert "--notion-parent" in capsys.readouterr().err
    assert cli.main(["render", finished_run.id, "--format", "notion",
                     "--notion-parent", "My-Page"]) == 2
    assert cli.main(["render", finished_run.id, "--format", "notion", "--notion-parent", parent,
                     "-o", "x"]) == 2
    assert "no --output" in capsys.readouterr().err
    with patch.dict("sys.modules", {"notion_client": None}):
        assert cli.main(["render", finished_run.id, "--format", "notion",
                         "--notion-parent", parent]) == 2
    assert "resnyn[notion]" in capsys.readouterr().err

    stored = json.loads((finished_run.path / "report.json").read_text())
    stored["sections"][0]["body"] = "\n".join(f"- item {n} [c1]" for n in range(230))
    client = MagicMock()
    client.pages.create.return_value = {"id": "ab-cd", "url": "https://www.notion.so/\x1b[31mabcd"}
    fake = SimpleNamespace(Client=MagicMock(return_value=client))
    before = sorted((p.name, p.read_bytes()) for p in finished_run.path.rglob("*") if p.is_file())
    with patch.dict("sys.modules", {"notion_client": fake}), \
            patch("resnyn.runs.report.rerender", return_value=("", stored)):
        assert cli.main(["render", finished_run.id, "--format", "notion", "--notion-parent",
                         f"https://www.notion.so/team/Add-face-{parent}?pvs=4"]) == 0
        captured = capsys.readouterr()
        assert captured.out == "https://www.notion.so/ [31mabcd\n"  # escape removed
        fake.Client.assert_called_once_with(auth="secret-token")
        created = client.pages.create.call_args.kwargs
        assert created["parent"] == {"page_id": parent}
        assert created["properties"]["title"]["title"][0]["text"]["content"] == "Pgvector vs Pinecone"
        batches = [created["children"]] + [
            call.kwargs["children"] for call in client.blocks.children.append.call_args_list]
        assert [len(batch) for batch in batches[:2]] == [100, 100] and len(batches) == 3
        assert [b for batch in batches for b in batch] == report.to_notion_blocks(stored)
        assert all(call.kwargs["block_id"] == "ab-cd"
                   for call in client.blocks.children.append.call_args_list)

        client.blocks.children.append.side_effect = RuntimeError("rate limited")
        monkeypatch.setattr(cli.config, "NOTION_PARENT_ID", parent)  # the default parent
        assert cli.main(["render", finished_run.id, "--format", "notion"]) == 2
        err = capsys.readouterr().err
        assert "is incomplete: blocks 101 to" in err and "rate limited" in err
        client.pages.create.side_effect = RuntimeError("object_not_found")
        assert cli.main(["render", finished_run.id, "--format", "notion"]) == 2
        assert "did not create the page: object_not_found" in capsys.readouterr().err
    assert "secret-token" not in captured.out + captured.err + err
    assert before == sorted(
        (p.name, p.read_bytes()) for p in finished_run.path.rglob("*") if p.is_file())


@pytest.mark.parametrize("gold, stored", [
    ("https://arxiv.org/abs/2605.21482", "https://arxiv.org/pdf/2605.21482v2.pdf"),
    ("arXiv:2605.21482v1", "http://export.arxiv.org/abs/2605.21482?context=cs.AI"),
    ("https://doi.org/10.48550/arXiv.2605.21482", "https://arxiv.org/html/2605.21482v3"),
    ("https://arxiv.org/abs/hep-th/9901001v2", "arxiv.org/pdf/hep-th/9901001"),
    ("10.1000/XYZ.123", "https://dx.doi.org/10.1000/xyz.123"),
    ("doi:10.1000/xyz.123", "https://doi.org/10.1000/xyz.123/"),
    ("http://www.example.com/a/", "https://example.com/a#top"),
])
def test_gold_sources_match_across_spellings_of_one_paper(gold, stored):
    assert metrics._source_key(gold) == metrics._source_key(stored)


@pytest.mark.parametrize("gold, stored", [
    ("https://arxiv.org/abs/2605.21482", "https://arxiv.org/abs/2605.21483"),
    ("https://arxiv.org/abs/2605.21482", "https://notarxiv.org/abs/2605.21482"),
    ("10.1000/xyz.123", "https://doi.org/10.1000/xyz.124"),
    ("https://example.com/a?page=1", "https://example.com/a?page=2"),
    ("https://example.com/10.1000/xyz", "10.1000/xyz"),
])
def test_gold_sources_do_not_match_a_different_source(gold, stored):
    assert metrics._source_key(gold) != metrics._source_key(stored)


def test_longest_stall_counts_calls_between_claims_and_verdicts():
    tools = ["start_run", "fetch", "fetch", "add_claim", "fetch", "record_verdict",
             "search_papers", "fetch", "find_passages", "finish_run"]
    assert metrics._longest_stall([{"tool": t} for t in tools]) == 4
    assert metrics._longest_stall([{"tool": t} for t in ["fetch"] * 7]) == 7
    assert metrics._longest_stall([]) == 0


def test_gold_doi_matches_the_landing_page_a_fetch_found_it_on():
    docs = [{"url": "https://www.nature.com/articles/s41586-024-07000-1",
             "doi": "10.1038/S41586-024-07000-1"}, {"url": "https://example.com/a"}]
    keys = metrics._document_keys(docs)
    assert metrics._source_key("https://doi.org/10.1038/s41586-024-07000-1") in keys
    assert metrics._source_key("http://example.com/a/") in keys
    assert len(keys) == 3


def test_a_gold_source_listed_as_alternatives_counts_once_when_any_is_read(finished_run,
                                                                           tmp_path):
    """A preprint and its published version are one work; reading either recalls it."""
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"question": "PGVECTOR or pinecone?", "gold_sources": [
        ["https://doi.org/10.1000/published", "https://example.com/a"],
        ["https://example.com/zzz", "arXiv:2605.21482"]]}) + "\n")
    (task,) = metrics.load_tasks(tasks)
    checked = metrics.score(finished_run, task)["checked"]
    assert (checked["gold_sources_stored"], checked["gold_sources_cited"]) == (0.5, 0.5)


@pytest.mark.parametrize("gold", ["https://example.com/a", [[]], [["x", 3]], [{"url": "x"}]])
def test_malformed_gold_sources_are_rejected(gold, tmp_path):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps({"question": "q", "gold_sources": gold}) + "\n")
    with pytest.raises(store.RunError, match="gold_sources"):
        metrics.load_tasks(tasks)


def test_any_unsupported_averages_to_the_share_of_runs_with_a_refuted_claim():
    """Its mean over runs is report-level, not claim-level; runs without claims are left out."""
    scores = [{"checked": {}, "self_reported": {"any_unsupported": v}}
              for v in (True, False, False, None)]
    assert metrics.mean_scores(scores)["self_reported"]["any_unsupported"] == 0.333
