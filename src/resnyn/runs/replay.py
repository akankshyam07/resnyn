"""Replay a run's trace offline and report where the rebuilt ledger differs.

The trace records every call that changed the run. Replaying those calls into a scratch
run must give the same ledger: the same extracted text from the cached response bodies,
the same passage offsets, the same quote matches. A difference means the extractor,
splitter or quote matcher changed since the run, or the fetch cache no longer holds the
page the run read.

Nothing here touches the network or the original run. Fetched pages come from the fetch
cache only. Text the host supplied (add_source, add_files) can't be re-derived, so it is
read from the run's own documents/ directory; the trace doesn't duplicate it.
"""

import re
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from resnyn.runs.store import Run, RunError
from resnyn.sources import cache
from resnyn.sources import fetch as fetch_source

# What store._clip appended to shortened strings; traces written before arguments were
# kept in full can contain it.
_CLIPPED = re.compile(r"… \[\d+ chars\]$")
# Compared where the original has the field; timestamps are expected to differ.
_DOCUMENT_FIELDS = ("id", "url", "title", "origin", "chars", "passages", "sha256",
                    "near_duplicate_of", "body_sha256")
_CLAIM_FIELDS = ("id", "text", "evidence", "independent_sources", "section", "verifiable",
                 "stance", "contradicts", "verdict", "verdict_note")


def replay(run: Run) -> dict[str, Any]:
    """Re-drive `run`'s trace into a scratch run and compare the two ledgers.

    Replay stops at the first call it cannot repeat: document and claim ids are handed
    out in order, so every later call would refer to the wrong ones.

    Returns {"run_id", "recorded": state-changing calls in the trace, "calls": how many
    of them replayed, "problems": the call that stopped the replay, if any,
    "differences": where the rebuilt ledger departs from the run's (only for what was
    rebuilt, when the replay stopped early), "identical": no problems or differences}.
    """
    problems: list[str] = []
    recorded = calls = 0
    manifest = run.manifest
    with tempfile.TemporaryDirectory(prefix="resnyn-replay-") as scratch:
        copy = Run.create(manifest["question"], manifest["playbook"],
                          manifest.get("constraints"), root=Path(scratch))
        for number, entry in enumerate(run.trace_entries(), 1):
            step = _STEPS.get(entry["tool"])
            if step is None:
                continue  # read-only tools, start_run and finish_run leave the ledger alone
            recorded += 1
            if problems:
                continue
            label = f"call {number} ({entry['tool']})"
            try:
                args, result = entry["args"], entry.get("result") or {}
                if _clipped(args):
                    raise RunError("its arguments were shortened by an older resnyn")
                step(run, copy, args, result)
                calls += 1
            except (RunError, fetch_source.FetchError, OSError) as exc:
                problems.append(f"{label}: {exc}")
            except (KeyError, TypeError, AttributeError) as exc:
                problems.append(f"{label}: malformed trace entry ({exc!r})")
        differences = _differences(run.ledger, copy.ledger, complete=not problems)
    return {"run_id": run.id, "recorded": recorded, "calls": calls, "problems": problems,
            "differences": differences, "identical": not problems and not differences}


def _clipped(value: Any) -> bool:
    """True if any string inside a trace argument was shortened when it was written."""
    if isinstance(value, str):
        return bool(_CLIPPED.search(value))
    if isinstance(value, dict):
        return any(_clipped(v) for v in value.values())
    if isinstance(value, list):
        return any(_clipped(v) for v in value)
    return False


def _fetch(run: Run, copy: Run, args: dict[str, Any], result: dict[str, Any]) -> None:
    """Rebuild a fetched document from the cached response body."""
    hit = cache.load(args["url"])
    if hit is None:
        raise RunError("the URL is not in the fetch cache")
    # Extracted the way the run did it, so installing the extract extra later doesn't
    # make every stdlib-extracted page look changed.
    recorded = run.document(result["doc_id"]).get("extractor", "") if "doc_id" in result else ""
    page = fetch_source._to_page(hit["url"], hit["body"], hit["content_type"], hit["encoding"],
                                 extractor=recorded)
    if recorded and page["extractor"] != recorded:
        raise RunError(f"the run extracted this page with {recorded}, this install used "
                       f"{page['extractor']} (trafilatura needs: pip install 'resnyn[extract]')")
    copy.add_document(page["url"], page["title"], page["text"], origin="fetch",
                      meta={"published": page["published"],
                            "content_type": page["content_type"],
                            "extractor": page["extractor"], "body_sha256": hit["sha256"],
                            **({"doi": page["doi"]} if "doi" in page else {})})


def _add_source(run: Run, copy: Run, args: dict[str, Any], result: dict[str, Any]) -> None:
    """Re-add host-supplied text, read from the document the original call stored."""
    doc = run.document(result["doc_id"])
    copy.add_document(args["url"], args["title"], run.document_text(doc["id"]), origin="host",
                      meta={"published": args.get("published", doc.get("published", ""))})


def _add_files(run: Run, copy: Run, args: dict[str, Any], result: dict[str, Any]) -> None:
    """Re-add the local files one call stored, from the run's copies of their text."""
    # ponytail: the trace keeps at most 20 handles per call, so the files are read off
    # the ledger instead: the unbroken stretch of local documents at the next free id.
    # Two add_files calls in a row replay as one; the resulting ledger is the same.
    for doc in run.ledger["documents"][len(copy.ledger["documents"]):]:
        if doc.get("origin") != "local":
            break
        copy.add_document(doc["url"], doc["title"], run.document_text(doc["id"]),
                          origin="local",
                          meta={k: doc[k] for k in ("published", "content_type", "extractor")
                                if k in doc})


_Step = Callable[[Run, Run, dict[str, Any], dict[str, Any]], Any]
_STEPS: dict[str, _Step] = {
    "set_outline": lambda run, copy, args, result: copy.set_outline(args["sections"]),
    "fetch": _fetch,
    "add_source": _add_source,
    "add_files": _add_files,
    "add_claim": lambda run, copy, args, result: copy.add_claim(
        args["claim"], args["evidence"], args.get("section", ""),
        args.get("verifiable", True), args.get("stance", ""), args.get("contradicts")),
    "record_verdict": lambda run, copy, args, result: copy.record_verdict(
        args["claim_id"], args["verdict"], args.get("note", "")),
    "add_open_question": lambda run, copy, args, result: copy.add_open_question(
        args["question"], args.get("reason", "")),
}


def _differences(original: dict[str, Any], rebuilt: dict[str, Any], complete: bool) -> list[str]:
    """Human-readable differences between the run's ledger and the replayed one.

    When the replay stopped early (`complete` is False) only the documents and claims it
    did rebuild are compared; what is missing is already explained by the problem.
    """
    out: list[str] = []
    for key in ("outline", "open_questions"):
        if complete and original[key] != rebuilt[key]:
            out.append(f"{key.replace('_', ' ')}: run {_short(original[key])}, "
                       f"replay {_short(rebuilt[key])}")
    _compare(out, "documents", original["documents"], rebuilt["documents"], _DOCUMENT_FIELDS,
             complete)
    old_spans, new_spans = _spans(original), _spans(rebuilt)
    for doc_id, spans in old_spans.items():
        if doc_id in new_spans and spans != new_spans[doc_id]:
            out.append(f"{doc_id} passage offsets differ")
    _compare(out, "claims", original["claims"], rebuilt["claims"], _CLAIM_FIELDS, complete)
    return out


def _compare(out: list[str], kind: str, original: list[dict[str, Any]],
             rebuilt: list[dict[str, Any]], fields: tuple[str, ...], complete: bool) -> None:
    """Append count and per-field differences between two ledger lists, matched by position."""
    if complete and len(original) != len(rebuilt):
        out.append(f"{kind}: {len(original)} in the run, {len(rebuilt)} after replay")
    for old, new in zip(original, rebuilt):
        for field in fields:
            if field in old and old[field] != new.get(field):
                out.append(f"{old['id']} {field}: run {_short(old[field])}, "
                           f"replay {_short(new.get(field))}")


def _spans(ledger: dict[str, Any]) -> dict[str, list[tuple[int, int]]]:
    """Passage offsets per document id."""
    spans: dict[str, list[tuple[int, int]]] = {}
    for passage in ledger["passages"]:
        spans.setdefault(passage["doc_id"], []).append((passage["start"], passage["end"]))
    return spans


def _short(value: Any, limit: int = 80) -> str:
    """A value as short text for a difference line."""
    text = value if isinstance(value, str) else repr(value)
    return text if len(text) <= limit else text[: limit - 1] + "…"
