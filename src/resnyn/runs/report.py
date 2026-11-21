"""Render a finished run into report.md and report.json.

The host writes the prose and cites ledger claims inline as [c3]. The renderer turns
those into numbered footnotes that quote the exact evidence, and records every problem it
finds (unknown claim ids, citing claims judged unsupported, sentences that cite nothing,
sections resting on one source) instead of hiding them.
"""

import json
import re
from typing import Any

from resnyn.runs import text as textutil
from resnyn.runs.store import Run, RunError, _now, _write_json_atomic

_CITE = re.compile(r"\[(c\d+(?:\s*,\s*c\d+)*)\]")
_CODE_BLOCK = re.compile(r"```.*?(?:```|\Z)", re.DOTALL)
# Shorter sentences are mostly transitions and headings-in-prose, not statements of fact.
MIN_SENTENCE_WORDS = 8


def render(run: Run, title: str, sections: list[dict[str, str]], summary: str) -> dict[str, Any]:
    """Write report.md / report.json for `run`, mark it finished, and return paths + warnings."""
    run._require_open()
    if not sections:
        raise RunError("finish_run needs at least one section")
    finished_at = _now()
    markdown, report = compose(run, title, sections, summary, finished_at)
    report_md = run.path / "report.md"
    report_md.write_text(markdown, encoding="utf-8")
    with run.lock:
        run.manifest["status"] = "finished"
        run.manifest["finished_at"] = finished_at
        run.save()
    _write_json_atomic(run.path / "report.json", report)
    return {
        "report_md": str(report_md),
        "report_json": str(run.path / "report.json"),
        "stats": report["stats"],
        "warnings": report["warnings"],
    }


def rerender(run: Run) -> tuple[str, dict[str, Any]]:
    """Rebuild a finished run's report from the title, summary and sections it was given.

    Writes nothing: finished runs are immutable, so the caller decides where the output
    goes. Useful after the renderer changes, or to get the report without the run directory.
    """
    try:
        stored = json.loads((run.path / "report.json").read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RunError(f"run {run.id} has no readable report.json; was finish_run called?") from exc
    return compose(run, stored.get("title", ""), stored.get("sections", []),
                   stored.get("summary", ""), run.manifest.get("finished_at") or _now())


def compose(
    run: Run, title: str, sections: list[dict[str, str]], summary: str, stamp: str
) -> tuple[str, dict[str, Any]]:
    """Build the report Markdown and the report.json content for `run`, without writing."""
    claims = {c["id"]: c for c in run.ledger["claims"]}
    footnotes: dict[str, int] = {}
    warnings: list[str] = []

    def replace(match: re.Match[str]) -> str:
        """Turn [c1, c3] into [1][2], numbering claims in order of first use."""
        refs = []
        for claim_id in (part.strip() for part in match.group(1).split(",")):
            claim = claims.get(claim_id)
            if claim is None:
                warnings.append(f"unknown claim {claim_id} cited")
                continue
            if claim["verdict"] == "unsupported":
                warnings.append(f"{claim_id} is cited but was judged unsupported")
            elif claim["verdict"] is None:
                warnings.append(f"{claim_id} is cited but has no verdict")
            footnotes.setdefault(claim_id, len(footnotes) + 1)
            refs.append(f"[^{footnotes[claim_id]}]")
        return "".join(refs)

    def check(label: str, body: str) -> dict[str, Any]:
        """Warn about uncited sentences and single-source reliance in one block of prose."""
        total, uncited = _sentences(body)
        if uncited:
            warnings.append(f"{label}: {len(uncited)} of {total} sentences cite no claims, "
                            f"e.g. \"{_one_line(uncited[0], 80)}\"")
        cited = [claims[cid] for cid in _cited_ids(body) if cid in claims]
        sources = sorted(run._independent_docs([e for c in cited for e in c["evidence"]]))
        return {"sentences": total, "uncited_sentences": uncited, "sources": sources}

    check("summary", summary)
    summary_md = _CITE.sub(replace, summary.strip())
    body_md: list[str] = []
    rendered_sections = []
    for section in sections:
        heading = (section.get("heading") or "").strip() or "Untitled"
        body = (section.get("body") or "").strip()
        checked = check(f'section "{heading}"', body)
        if len(checked["sources"]) == 1:
            warnings.append(
                f'section "{heading}" rests on a single source ({checked["sources"][0]})')
        rendered = _CITE.sub(replace, body)
        body_md.append(f"## {heading}\n\n{rendered}\n")
        rendered_sections.append({"heading": heading, "body": body, **checked})

    manifest = run.manifest
    lines = [f"# {title.strip() or manifest['question']}", ""]
    lines.append(f"**Question:** {manifest['question']}  ")
    if manifest.get("constraints"):
        lines.append(f"**Constraints:** {'; '.join(manifest['constraints'])}  ")
    lines.append(f"**Run:** `{run.id}` · {stamp}")
    lines.append("")
    if summary_md:
        lines += [summary_md, ""]
    lines += body_md

    questions = run.ledger["open_questions"]
    if questions:
        lines += ["## Open questions", ""]
        lines += [f"- {q['question']}" + (f" — {q['reason']}" if q["reason"] else "")
                  for q in questions]
        lines.append("")

    stats = run.stats()
    lines += ["## About this report", "", _quality_line(stats), ""]
    if warnings:
        lines += ["Warnings:", ""] + [f"- {w}" for w in dict.fromkeys(warnings)] + [""]

    for claim_id, number in footnotes.items():
        lines.append(f"[^{number}]: {_footnote(run, claims[claim_id])}")
    lines.append("")

    report = {
        "run_id": run.id,
        "title": title,
        "question": manifest["question"],
        "constraints": manifest.get("constraints", []),
        "summary": summary,
        "sections": rendered_sections,
        "cited_claims": [claims[cid] for cid in footnotes],
        "open_questions": questions,
        "documents": run.ledger["documents"],
        "stats": stats,
        "warnings": list(dict.fromkeys(warnings)),
    }
    return "\n".join(lines), report


def _cited_ids(text: str) -> list[str]:
    """Claim ids cited in `text`, in order, with repeats."""
    return [part.strip() for m in _CITE.finditer(text) for part in m.group(1).split(",")]


def _sentences(body: str) -> tuple[int, list[str]]:
    """Count the statement sentences in `body` and return those with no [cN] citation.

    Headings, tables and code are skipped, and so are sentences under MIN_SENTENCE_WORDS.
    A citation placed after the full stop ("... fast. [c1]") stays with its sentence,
    because the splitter only breaks before a capital letter or digit.
    """
    total = 0
    uncited: list[str] = []
    for paragraph in re.split(r"\n\s*\n", _CODE_BLOCK.sub("", body)):
        paragraph = paragraph.strip()
        if paragraph.startswith(("#", "|")):
            continue
        for sentence in textutil._SENTENCE_END.split(paragraph):
            if len(_CITE.sub("", sentence).split()) < MIN_SENTENCE_WORDS:
                continue
            total += 1
            if not _CITE.search(sentence):
                uncited.append(" ".join(sentence.split()))
    return total, uncited


def _quality_line(stats: dict[str, Any]) -> str:
    """One-sentence summary of how well-grounded the run is."""
    rate = stats["support_rate"]
    rate_text = f"{rate:.0%} of judged claims supported" if rate is not None else "no claims judged"
    return (
        f"{stats['claims']} claims from {stats['independent_documents']} independent sources "
        f"across {stats['domains']} domains; {rate_text}; "
        f"{stats['claims_single_source']} claims rest on a single source; "
        f"{stats['open_questions']} open questions."
    )


def _footnote(run: Run, claim: dict[str, Any]) -> str:
    """Footnote text: verdict plus each quote with its source."""
    verdict = claim["verdict"] or "not judged"
    parts = [f"*{verdict}*"]
    for item in claim["evidence"]:
        doc = run.document(item["doc_id"])
        label = doc["title"] or doc["url"] or doc["id"]
        source = f"[{label}]({doc['url']})" if doc["url"] else label
        parts.append(f"“{_one_line(item['quote'])}” — {source}")
    return " · ".join(parts)


def _one_line(text: str, limit: int = 300) -> str:
    """Collapse whitespace and shorten a quote for a footnote."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"
