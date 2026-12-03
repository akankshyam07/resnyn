"""The `resnyn` command: read run directories without an MCP client.

    resnyn inspect [run_id]     list runs, or show one run's sources, claims and trace
    resnyn render <run_id>      rebuild a finished run's report (md, json, html, docx, pdf,
                                or a page in your Notion workspace)
    resnyn replay <run_id>      re-drive a run's trace offline, report ledger differences
    resnyn eval [run_id ...]    score runs from their ledgers, compared by playbook or host
    resnyn bench --tasks FILE   drive claude or codex headless through a task set, then eval
    resnyn doctor               the doctor tool's checks, exit status 1 if not ready

Read-only: nothing here changes a run or appends to its trace. Like the server, it makes
no model calls. `render --format notion` is the one command that writes outside this
machine, and only with a token and parent page you supply. `bench` starts a host agent, which makes new runs through its own resnyn
server; the command itself only reads them afterwards.
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from resnyn import config
from resnyn.agent.sanitize import sanitize_title
from resnyn.runs import report, store
from resnyn.runs.store import Run, RunError

# Source titles, URLs and quotes are third-party text; printed raw, an escape sequence in
# one could rewrite the terminal. C0/C1 controls (incl. ESC, newlines) become spaces.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]+")


def _plain(text: Any, limit: int = 0) -> str:
    """Third-party text made safe for one terminal line, optionally shortened."""
    flat = " ".join(_CONTROL.sub(" ", sanitize_title(str(text or ""))).split())
    return flat if not limit or len(flat) <= limit else flat[: limit - 1] + "…"


def trace_summary(run: Run) -> dict[str, Any]:
    """Tool-call counts and total tool time from a run's trace.jsonl."""
    calls: Counter[str] = Counter()
    total_ms = 0
    for entry in run.trace_entries():
        calls[entry["tool"]] += 1
        try:
            total_ms += int(entry.get("ms") or 0)
        except (ValueError, TypeError):
            continue
    return {"calls": sum(calls.values()), "ms": total_ms, "by_tool": dict(calls.most_common())}


def _list_runs(limit: int, as_json: bool) -> int:
    """Print recent runs, newest first."""
    runs = store.list_runs(limit)
    if as_json:
        print(json.dumps(runs, indent=2, ensure_ascii=False))
    elif not runs:
        print(f"no runs in {store.runs_dir()}")
    else:
        for r in runs:
            print(f"{r['run_id']}  [{r['status']}]  {_plain(r['question'], 70)}")
    return 0


def _inspect(run: Run, verdict: str, as_json: bool) -> int:
    """Print one run: manifest, sources, outline readiness, claims, open questions, trace."""
    manifest, ledger, stats = run.manifest, run.ledger, run.stats()
    sufficiency, trace = run.sufficiency(), trace_summary(run)
    claims = [c for c in ledger["claims"]
              if not verdict or (c["verdict"] or "unjudged") == verdict]
    if as_json:
        print(json.dumps({"manifest": manifest, "stats": stats, "sufficiency": sufficiency,
                          "trace": trace, "documents": ledger["documents"], "claims": claims,
                          "open_questions": ledger["open_questions"]},
                         indent=2, ensure_ascii=False))
        return 0

    print(f"Run {run.id}  [{manifest['status']}]")
    print(f"Question: {_plain(manifest['question'])}")
    print(f"Playbook: {manifest['playbook']}"
          f"{' · profile ' + _plain(manifest['profile']) if manifest.get('profile') else ''}"
          f" · created {manifest['created_at']}"
          + (f" · finished {manifest['finished_at']}" if manifest.get("finished_at") else ""))
    if manifest.get("constraints"):
        print(f"Constraints: {_plain('; '.join(manifest['constraints']))}")
    if manifest.get("host"):
        print(f"Host: {_plain(manifest['host'].get('name'))} "
              f"{_plain(manifest['host'].get('version'))}")
    print(f"Directory: {run.path}")

    cited = {e["doc_id"] for c in ledger["claims"] for e in c["evidence"]}
    print(f"\nSources ({stats['documents']}; {stats['uncited_documents']} uncited, "
          f"{stats['domains']} domains)")
    for d in ledger["documents"]:
        flags = ("" if d["id"] in cited else "  [uncited]") + (
            f"  [near-duplicate of {d['near_duplicate_of']}]" if d.get("near_duplicate_of") else "")
        print(f"  {d['id']:<4} {d.get('origin', ''):<6} {_plain(d['title'], 60)} — "
              f"{_plain(d['url'], 80)}{flags}")

    if sufficiency["sections"]:
        print("\nOutline")
        for s in sufficiency["sections"]:
            state = "ready" if s["ready"] else "missing: " + ", ".join(s["missing"])
            print(f"  {s['id']:<4} {_plain(s['heading'], 50)} — {s['supported_claims']}/"
                  f"{s['claims']} supported, {s['independent_sources']} sources ({state})")

    rate = stats["support_rate"]
    print(f"\nClaims ({stats['claims']}: {stats['claims_supported']} supported, "
          f"{stats['claims_partial']} partial, {stats['claims_unsupported']} unsupported, "
          f"{stats['claims_unjudged']} unjudged; support rate "
          f"{'n/a' if rate is None else format(rate, '.0%')}; "
          f"{stats['claims_single_source']} single-source)"
          + (f" — showing {verdict}" if verdict else ""))
    for c in claims:
        docs = ",".join(sorted({e["doc_id"] for e in c["evidence"]}))
        print(f"  {c['id']:<4} {c['verdict'] or 'unjudged':<11} {c.get('section') or '-':<4} "
              f"{docs:<8} {_plain(c['text'], 100)}")
        if c.get("verdict_note"):
            print(f"       note: {_plain(c['verdict_note'], 100)}")

    if ledger["open_questions"]:
        print("\nOpen questions")
        for q in ledger["open_questions"]:
            reason = f" — {_plain(q['reason'], 80)}" if q["reason"] else ""
            print(f"  {q['id']:<4} {_plain(q['question'], 100)}{reason}")

    tools = ", ".join(f"{tool} {n}" for tool, n in trace["by_tool"].items())
    print(f"\nTrace: {trace['calls']} tool calls, {trace['ms'] / 1000:.1f} s in tools"
          + (f" ({tools})" if tools else ""))
    return 0


def _render(run: Run, fmt: str, output: str, notion_parent: str = "") -> int:
    """Rebuild a finished run's report and print it, write it to `output`, or (notion)
    create a page for it and print the page's URL."""
    markdown, data = report.rerender(run)
    if fmt == "notion":
        if output:
            raise RunError("--format notion writes to Notion and takes no --output")
        url = report.write_notion(data, notion_parent or config.NOTION_PARENT_ID,
                                  config.NOTION_API_KEY)
        for warning in data["warnings"]:
            print(f"warning: {_plain(warning)}", file=sys.stderr)
        print(_plain(url))
        return 0
    writers = {"docx": report.write_docx, "pdf": report.write_pdf}
    if fmt in writers and not output:
        raise RunError(f"--format {fmt} needs --output")
    if fmt == "md":
        text = markdown
    elif fmt == "html":
        text = report.to_html(data)
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if not output:
        sys.stdout.write(text)
        return 0
    target = Path(output).expanduser().resolve()
    if target.is_relative_to(run.path.resolve()):
        raise RunError("finished runs are immutable; choose an --output outside the run directory")
    if fmt in writers:
        writers[fmt](data, target)
    else:
        target.write_text(text, encoding="utf-8")
    for warning in data["warnings"]:
        print(f"warning: {_plain(warning)}", file=sys.stderr)
    print(target)
    return 0


def _replay(run: Run, as_json: bool) -> int:
    """Re-drive a run's trace offline; exit status 1 when the rebuilt ledger differs."""
    from resnyn.runs.replay import replay  # imported here so inspect/render don't load httpx

    result = replay(run)
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Replayed {result['calls']} of {result['recorded']} recorded calls of run "
              f"{run.id} offline.")
        for problem in result["problems"]:
            print(f"  stopped at {_plain(problem, 200)}")
        for difference in result["differences"]:
            print(f"  differs: {_plain(difference, 200)}")
        print("The rebuilt ledger matches the run." if result["identical"]
              else "The rebuilt ledger does not match the run.")
    return 0 if result["identical"] else 1


def _eval(run_ids: list[str], tasks_file: str, limit: int, as_json: bool,
          by: str = "playbook") -> int:
    """Score runs from their ledgers and print a Markdown comparison by playbook or host.

    Without run ids the most recent `limit` runs are scored; with a task set, only those
    answering one of its questions.
    """
    from resnyn.runs import metrics
    from resnyn.runs.text import normalise

    tasks = metrics.load_tasks(Path(tasks_file).expanduser()) if tasks_file else []
    scores = []
    for run_id in run_ids or [r["run_id"] for r in store.list_runs(limit)]:
        run = Run.open(run_id)
        task = metrics.task_for(run, tasks)
        if task or run_ids or not tasks:
            scores.append(metrics.score(run, task))
    if not scores:
        raise RunError("no runs to score")
    answered = {s["task"] for s in scores}
    result: dict[str, Any] = {"runs": scores}
    for key in ("playbook", "host"):
        groups: dict[str, list[dict[str, Any]]] = {}
        for s in scores:
            groups.setdefault(s[key] or "-", []).append(s)
        result[f"by_{key}"] = {name: {"runs": len(g), **metrics.mean_scores(g)}
                               for name, g in sorted(groups.items())}
        result[f"paired_by_{key}"] = metrics.paired(scores, key)
        result[f"repeated_by_{key}"] = metrics.repeated(scores, key)
    result["tasks_without_run"] = [t["id"] for t in tasks if t["id"] not in answered]
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    means = result[f"by_{by}"]
    notes = {
        "checked": ("Checked by resnyn", "Re-derived from the stored files; no model involved."),
        "self_reported": ("Self-reported by the host", "The host's verdicts on its own "
                          "evidence, as shares of all claims; any_unsupported is the share of "
                          "runs with at least one. A self-assessment, not a score."),
    }

    def tables(columns: dict[str, Any], title: str, scope: str) -> None:
        """Print one metric table per group, a column of means per playbook or host."""
        for group in metrics.GROUPS:
            print(f"\n## {notes[group][0]}{title}\n\n{notes[group][1]} Means per {by}{scope}.\n")
            print(_row(["metric", *(f"{p} ({m['runs']})" for p, m in columns.items())]))
            print(_row(["---"] * (len(columns) + 1)))
            for key in scores[0][group]:
                print(_row([key, *(_value(m[group][key]) for m in columns.values())]))

    print(f"# resnyn eval: {len(scores)} run{'s' if len(scores) != 1 else ''}")
    tables(means, "", "")
    if len(means) > 1:
        # A mean over different questions says more about the questions than the group.
        pairs = result[f"paired_by_{by}"]
        shared, asked = len(pairs["questions"]), len({normalise(s["question"]) for s in scores})
        print(f"\n{shared} of {asked} questions have "
              f"a run in every {by} column; the means cover all runs, so they compare "
              "like with like only where those numbers match.")
        if 0 < shared < asked:
            tables(pairs["means"], ", shared questions only",
                   f" over the {shared} question{'s' if shared != 1 else ''} every column answered")
    if repeats := result[f"repeated_by_{by}"]:
        print("\n## Repeated questions\n\nQuestions with a reference answer that a "
              f"{by} ran more than once: the share some run answered and the share every "
              "run answered. A gap between the two is unreliability one run hides. "
              "answer_pass_at_k and answer_pass_hat_k estimate the same at one k for "
              "every column, since runs per question differ; the _se rows are their "
              "standard errors over questions. cited_source_overlap is the mean "
              "pairwise Jaccard of the runs' cited sources: low means each run rests on "
              "different evidence.\n")
        print(_row(["metric", *repeats]))
        print(_row(["---"] * (len(repeats) + 1)))
        for key in next(iter(repeats.values())):
            print(_row([key, *(_value(r[key]) for r in repeats.values())]))
    print("\n## Runs\n")
    print(_row(["run", "playbook", "host", "status", "task", "quote validity",
                "uncited sentences", "supported", "partial", "unsupported"]))
    print(_row(["---"] * 10))
    for s in scores:
        checked, verdicts = s["checked"], s["self_reported"]
        print(_row([s["run_id"], s["playbook"], s["host"] or "-", s["status"], s["task"] or "-",
                    _value(checked["quote_validity"]), _value(checked["uncited_sentence_rate"]),
                    *(_value(verdicts[v]) for v in store.VERDICTS)]))
    if result["tasks_without_run"]:
        print(f"\nTasks with no run: {_plain(', '.join(result['tasks_without_run']))}")
    return 0


def _bench(tasks_file: str, host: str, playbook: str, timeout: float, model: str,
           limit: int, as_json: bool, repeat: int = 1) -> int:
    """Run the host agent headless on each task, then score the runs it finished or left.

    With `repeat` above one the whole task set runs that many times, one pass after
    another. Exit status 1 when any task ended without a finished run.
    """
    from resnyn.runs import metrics, runner
    from resnyn.runs.playbooks import PLAYBOOKS

    if playbook not in PLAYBOOKS:
        raise RunError(f"unknown playbook {playbook!r}; choose from {', '.join(PLAYBOOKS)}")
    tasks = metrics.load_tasks(Path(tasks_file).expanduser())
    tasks = tasks[:limit] if limit else tasks
    if not tasks:
        raise RunError(f"{tasks_file} holds no tasks")
    results = []
    for number, task in enumerate(tasks * repeat, 1):
        if not as_json:
            print(f"[{number}/{len(tasks) * repeat}] {_plain(task['id'])}: {host} is researching "
                  f"{_plain(task['question'], 70)}", file=sys.stderr, flush=True)
        result = runner.run_task(task, host, playbook, timeout, model)
        results.append(result)
        if not as_json:
            print(f"    {result['run_id'] or 'no run'}  [{result['status']}]  "
                  f"{result['seconds']:g} s"
                  + (f"  {_plain(result['error'], 300)}" if result["error"] else ""),
                  file=sys.stderr, flush=True)
    run_ids = [r["run_id"] for r in results if r["run_id"]]
    if as_json:
        scores = [metrics.score(Run.open(run_id), metrics.task_for(Run.open(run_id), tasks))
                  for run_id in run_ids]
        print(json.dumps({"host": host, "playbook": playbook, "model": model,
                          "tasks": results, "runs": scores}, indent=2, ensure_ascii=False))
    elif run_ids:
        _eval(run_ids, tasks_file, len(run_ids), False)
    return 0 if all(r["status"] == "finished" for r in results) else 1


def _value(value: Any) -> str:
    """A metric for a table cell: n/a when it had nothing to divide by."""
    if value is None:
        return "n/a"
    return ("no", "yes")[value] if isinstance(value, bool) else f"{value:g}"


def _row(cells: list[Any]) -> str:
    """One Markdown table row; cell text is made terminal-safe and cannot break the table."""
    return "| " + " | ".join(_plain(c).replace("|", "\\|") for c in cells) + " |"


def _doctor(as_json: bool) -> int:
    """Print the doctor tool's checks; exit status 1 when something is broken."""
    from resnyn.server import doctor  # imported here so inspect/render don't load FastMCP

    result = doctor()
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        for name, status in result["checks"].items():
            print(f"{name:<12} {status}")
        installed = [name for name, ok in result["extras"].items() if ok]
        print(f"{'extras':<12} {', '.join(installed) or 'none'}")
        print("ready" if result["ready"] else "not ready")
    return 0 if result["ready"] else 1


def _parser() -> argparse.ArgumentParser:
    """Argument parser for the resnyn command."""
    parser = argparse.ArgumentParser(
        prog="resnyn", description="Inspect resnyn research runs. The MCP server is resnyn-mcp.")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect = commands.add_parser("inspect", help="list runs, or show one run")
    inspect.add_argument("run_id", nargs="?", help="omit to list recent runs")
    inspect.add_argument("--verdict", default="",
                         choices=[*store.VERDICTS, "unjudged"], help="show only these claims")
    inspect.add_argument("--limit", type=int, default=20, help="runs to list (default 20)")
    inspect.add_argument("--json", action="store_true", help="machine-readable output")

    render = commands.add_parser("render", help="rebuild a finished run's report")
    render.add_argument("run_id")
    render.add_argument("--format", choices=["md", "json", "html", "docx", "pdf", "notion"],
                        default="md",
                        help="docx and pdf need --output; docx needs the docx extra, pdf a "
                             "Chromium-family browser; notion creates a page in your "
                             "workspace (notion extra, NOTION_API_KEY)")
    render.add_argument("-o", "--output", default="", help="write here instead of stdout")
    render.add_argument("--notion-parent", default="", metavar="PAGE",
                        help="id or URL of the Notion page the report goes under "
                             "(default: NOTION_PARENT_ID)")

    replay = commands.add_parser(
        "replay", help="re-drive a run's trace against the fetch cache, offline")
    replay.add_argument("run_id")
    replay.add_argument("--json", action="store_true", help="machine-readable output")

    evaluate = commands.add_parser(
        "eval", help="score runs from their ledgers and compare playbooks or hosts (Markdown)")
    evaluate.add_argument("run_ids", nargs="*", metavar="run_id",
                          help="omit to score recent runs")
    evaluate.add_argument("--tasks", default="", metavar="FILE",
                          help="JSONL task set: question, optional reference_answer and "
                               "gold_sources; runs are matched to tasks by question")
    evaluate.add_argument("--by", choices=["playbook", "host"], default="playbook",
                          help="one column of means per playbook (default) or per host: the "
                               "MCP client that drove the run, with the model when resnyn "
                               "bench --model recorded one")
    evaluate.add_argument("--limit", type=int, default=20,
                          help="recent runs to consider when none are named (default 20)")
    evaluate.add_argument("--json", action="store_true", help="machine-readable output")

    bench = commands.add_parser(
        "bench", help="drive a host agent headless through a task set, then score the runs",
        description="Starts the agent once per task, in an empty directory, with this "
                    "resnyn as its only MCP server. The agent runs on the plan it is signed "
                    "in to; resnyn calls no model. Only the question reaches the agent.")
    bench.add_argument("--tasks", required=True, metavar="FILE", help="JSONL task set, as for eval")
    bench.add_argument("--host", choices=["claude", "codex"], default="claude",
                       help="claude -p or codex exec (default claude)")
    bench.add_argument("--playbook", default="iterative", help="playbook every task uses")
    bench.add_argument("--model", default="", help="passed to the agent's --model")
    bench.add_argument("--timeout", type=float, default=1800,
                       help="seconds allowed per task (default 1800)")
    bench.add_argument("--limit", type=int, default=0, help="only the first N tasks")
    bench.add_argument("--repeat", type=int, default=1, metavar="N",
                       help="run the task set N times, so eval can say whether every run "
                            "of a question found its answer (default 1)")
    bench.add_argument("--json", action="store_true", help="machine-readable output")

    doctor = commands.add_parser("doctor", help="check configuration")
    doctor.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point of the `resnyn` command; returns the process exit status."""
    args = _parser().parse_args(argv)
    try:
        if args.command == "doctor":
            return _doctor(args.json)
        if args.command == "bench":
            return _bench(args.tasks, args.host, args.playbook, max(1.0, args.timeout),
                          args.model, max(0, args.limit), args.json,
                          max(1, min(args.repeat, 20)))
        if args.command == "eval":
            return _eval(args.run_ids, args.tasks, max(1, min(args.limit, 200)), args.json,
                         args.by)
        if args.command == "replay":
            return _replay(Run.open(args.run_id), args.json)
        if args.command == "render":
            return _render(Run.open(args.run_id), args.format, args.output,
                           args.notion_parent)
        if not args.run_id:
            return _list_runs(max(1, min(args.limit, 200)), args.json)
        return _inspect(Run.open(args.run_id), args.verdict, args.json)
    except (RunError, OSError) as exc:
        print(f"resnyn: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
