"""Evaluation metrics for a run, computed from its directory alone.

Two groups, kept apart on purpose. `checked` is what resnyn re-derives from the stored
files: quotes compared with the source text again, report sentences that cite nothing,
source counts, the trace. `self_reported` is the host's verdicts on its own evidence. LLM
judges are weakest at exactly that task (REFLECT, arXiv 2605.19196), and judges with the
same F1 differ in how readily they pass a claim (arXiv 2607.08700), so the whole verdict
distribution is reported as a self-assessment, never as one score.

Read-only, and like the rest of resnyn it calls no model.
"""

import json
import math
import re
import statistics
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from resnyn.runs import report
from resnyn.runs import text as textutil
from resnyn.runs.store import VERDICTS, Run, RunError

GROUPS = ("checked", "self_reported")


def load_tasks(path: Path) -> list[dict[str, Any]]:
    """Read a task set: one JSON object per line.

    `question` is required. `id` defaults to t<line number>; `reference_answer` (a short
    string) and `gold_sources` (a list of URLs, DOIs or arXiv ids) are optional. A gold
    source may itself be a list: alternative addresses of one work (a preprint and its
    published version), any one of which counts.
    """
    tasks = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            task = json.loads(line)
        except ValueError as exc:
            raise RunError(f"{path}:{n}: not valid JSON ({exc})") from exc
        if not isinstance(task, dict) or not str(task.get("question") or "").strip():
            raise RunError(f"{path}:{n}: a task needs a non-empty \"question\"")
        gold = task.get("gold_sources") or []
        if not isinstance(gold, list) or not all(
                isinstance(g, str) or isinstance(g, list) and g
                and all(isinstance(a, str) for a in g) for g in gold):
            raise RunError(f"{path}:{n}: \"gold_sources\" must be a list of URLs, DOIs or "
                           "arXiv ids, or of non-empty lists of alternatives")
        tasks.append({**task, "id": str(task.get("id") or f"t{n}")})
    return tasks


def task_for(run: Run, tasks: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The task whose question is the run's question (case and whitespace folded)."""
    question = textutil.normalise(run.manifest["question"])
    return next((t for t in tasks if textutil.normalise(str(t["question"])) == question), None)


def host_label(manifest: dict[str, Any]) -> str:
    """The agent that drove a run: its MCP client name, plus the model when one was recorded.

    Empty for runs from before the manifest kept the client. The model is the one `resnyn
    bench --model` asked for, not something resnyn verified.
    """
    host = manifest.get("host") or {}
    name, model = str(host.get("name") or ""), str(host.get("model") or "")
    return f"{name} ({model})" if name and model else name or model


def score(run: Run, task: dict[str, Any] | None = None) -> dict[str, Any]:
    """Metrics of one run; every rate is None when it has nothing to divide by.

    Sentence metrics and `answer_found` need a finished run and are None otherwise. The
    report is rebuilt rather than read, so runs finished by older versions are scored by
    the same rules.
    """
    task = task or {}
    ledger, stats, manifest = run.ledger, run.stats(), run.manifest
    claims, documents = ledger["claims"], ledger["documents"]
    evidence = [e for c in claims for e in c["evidence"]]
    texts: dict[str, str] = {}
    cited = {e["doc_id"] for e in evidence}
    origins = [d.get("origin") for d in documents if d["id"] in cited]
    entries = run.trace_entries()

    try:
        rendered = report.rerender(run)[1]
    except RunError:
        rendered = None
    statements = prose = None
    if rendered:
        statements = rendered["summary_statements"] + [
            s for section in rendered["sections"] for s in section["statements"]]
        prose = " ".join([rendered["summary"], *(s["body"] for s in rendered["sections"])])
    uncited = None if statements is None else sum(1 for s in statements if not s["claims"])

    # One set of keys per gold work; duplicates (the same work listed twice) count once.
    gold = list({frozenset(_source_key(str(a)) for a in (g if isinstance(g, list) else [g]))
                 for g in task.get("gold_sources") or []})
    stored_keys = _document_keys(documents)
    cited_keys = _document_keys(d for d in documents if d["id"] in cited)
    reference = textutil.normalise(str(task.get("reference_answer") or ""))
    return {
        "run_id": run.id,
        "task": task.get("id"),
        "question": manifest["question"],
        "playbook": manifest.get("playbook", ""),
        "host": host_label(manifest),
        "status": manifest["status"],
        # Match keys of the cited documents, for source overlap across repeated runs.
        "cited_sources": sorted(cited_keys),
        "checked": {
            "claims": len(claims),
            "quotes": len(evidence),
            "quote_validity": _share(sum(_quote_holds(run, e, texts) for e in evidence),
                                     len(evidence)),
            "claims_single_source": stats["claims_single_source"],
            "sentences": None if statements is None else len(statements),
            "uncited_sentences": uncited,
            "uncited_sentence_rate": _share(uncited, len(statements or [])),
            "single_source_sections": None if rendered is None else sum(
                1 for s in rendered["sections"] if len(s["sources"]) == 1),
            # Structure is the one FINDER checklist dimension (arXiv 2512.01948) that needs
            # no model; None when the run asked for no profile.
            "missing_profile_sections": len(rendered["profile"]["missing_sections"])
            if rendered and rendered["profile"] else None,
            "documents": stats["documents"],
            "independent_documents": stats["independent_documents"],
            "domains": stats["domains"],
            "uncited_documents": stats["uncited_documents"],
            # Only a fetched URL was resolved by resnyn; the host vouches for the others.
            "cited_fetched": origins.count("fetch"),
            "cited_host_supplied": origins.count("host"),
            "cited_local": origins.count("local"),
            "open_questions": stats["open_questions"],
            "tool_calls": len(entries),
            "tool_seconds": round(sum(_number(e.get("ms")) for e in entries) / 1000, 1),
            "longest_stall": _longest_stall(entries),
            "wall_clock_seconds": _seconds(manifest.get("created_at"),
                                           manifest.get("finished_at")),
            "gold_sources_stored": _share(sum(1 for g in gold if g & stored_keys), len(gold)),
            "gold_sources_cited": _share(sum(1 for g in gold if g & cited_keys), len(gold)),
            # ponytail: containment after folding fits short reference answers (a name, a
            # number). Grading a long answer takes judgement, which is the host's job.
            "answer_found": (reference in textutil.normalise(prose)
                             if reference and prose is not None else None),
            # Whether the answer rests on evidence: found in a verified quote of a claim the
            # report cites, not only in the host's prose (AcquaBench, arXiv 2607.24054: a
            # correct answer does not show what it came from).
            "answer_quoted": (any(reference in textutil.normalise(e["quote"])
                                  for c in rendered["cited_claims"] for e in c["evidence"])
                              if reference and rendered else None),
            "answer_queried_first": _answer_queried_first(run, entries, reference),
            "contradictions_both_cited": _both_sides_cited(claims, rendered),
        },
        "self_reported": {
            **{v: _share(stats[f"claims_{v}"], len(claims)) for v in VERDICTS},
            "unjudged": _share(stats["claims_unjudged"], len(claims)),
            "support_rate": stats["support_rate"],
            # Averaged over runs this is the share of reports with at least one refuted
            # claim, which a low claim-level rate hides (arXiv 2611.04375: 1-2% of claims,
            # 37-41% of memos).
            "any_unsupported": stats["claims_unsupported"] > 0 if claims else None,
        },
    }


def mean_scores(scores: list[dict[str, Any]]) -> dict[str, Any]:
    """Mean of every metric over `scores` (at least one); runs without a value are left out."""
    return {group: {key: _mean([s[group][key] for s in scores]) for key in scores[0][group]}
            for group in GROUPS}


def paired(scores: list[dict[str, Any]], key: str) -> dict[str, Any]:
    """Means per `key` ("playbook" or "host") over the questions every group has a run for.

    A question counts once per group: several runs of it by one group are averaged before
    the mean over questions, so a group that repeated a question does not weigh it more.
    `questions` lists the shared questions with each group's run ids; `means` is empty
    when no question is shared.
    """
    groups: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for s in scores:
        question = textutil.normalise(s["question"])
        groups.setdefault(s[key] or "-", {}).setdefault(question, []).append(s)
    names = sorted(groups)
    first = groups[names[0]] if names else {}
    shared = [q for q in first if all(q in groups[name] for name in names)]
    return {
        "questions": [{"question": first[q][0]["question"], "task": first[q][0]["task"],
                       "runs": {name: [s["run_id"] for s in groups[name][q]] for name in names}}
                      for q in shared],
        "means": {name: {"runs": sum(len(groups[name][q]) for q in shared),
                         **mean_scores([mean_scores(groups[name][q]) for q in shared])}
                  for name in names} if shared else {},
    }


def repeated(scores: list[dict[str, Any]], key: str) -> dict[str, Any]:
    """Answer consistency per `key` over questions it ran at least twice with a reference.

    `answer_found_any_run` is the share of those questions some run answered (pass@k
    style), `answer_found_every_run` the share every run answered (pass^k with k = the
    runs made). One correct run overstates reliability: Thinkingbox (arXiv 2608.19741)
    sees the best model fall from 66.5% pass@1 to 47.5% pass^20. Runs per question vary,
    so `answer_pass_at_k` and `answer_pass_hat_k` estimate both at one `k`, the fewest
    runs any repeated question has across all groups, with the unbiased estimators
    1 - C(n-c, k)/C(n, k) and C(c, k)/C(n, k) for c of n runs answered (arXiv
    2611.19614), so columns compare at the same k. `answer_pass_at_k_se` and
    `answer_pass_hat_k_se` are the standard errors of those means over questions (None
    below two): two columns whose gap is smaller than their errors are not told apart.
    `cited_source_overlap` is the mean over questions of the mean pairwise Jaccard of the
    runs' cited sources: one deep research system repeating a prompt ten times shares
    under 2% of its citations between runs (arXiv 2610.26421), so a correct answer can
    rest on different evidence each time. Pairs where neither run cites anything are left
    out. Groups with no repeated question are left out.
    """
    groups: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for s in scores:
        if s["checked"]["answer_found"] is not None:
            groups.setdefault(s[key] or "-", {}).setdefault(
                textutil.normalise(s["question"]), []).append(s)
    repeats = {name: [r for r in questions.values() if len(r) > 1]
               for name, questions in sorted(groups.items())}
    repeats = {name: runs for name, runs in repeats.items() if runs}
    k = min((len(r) for runs in repeats.values() for r in runs), default=0)
    result = {}
    for name, repeated_runs in repeats.items():
        runs = [[s["checked"] for s in r] for r in repeated_runs]
        found = [(len(r), sum(bool(c["answer_found"]) for c in r)) for r in runs]
        pass_at = [1 - math.comb(n - c, k) / math.comb(n, k) for n, c in found]
        pass_hat = [math.comb(c, k) / math.comb(n, k) for n, c in found]
        result[name] = {
            "questions": len(runs),
            "runs": sum(map(len, runs)),
            "answer_found_any_run": _share(
                sum(any(c["answer_found"] for c in r) for r in runs), len(runs)),
            "answer_found_every_run": _share(
                sum(all(c["answer_found"] for c in r) for r in runs), len(runs)),
            "answer_quoted_every_run": _share(
                sum(all(c["answer_quoted"] for c in r) for r in runs), len(runs)),
            "k": k,
            "answer_pass_at_k": _mean(pass_at),
            "answer_pass_at_k_se": _standard_error(pass_at),
            "answer_pass_hat_k": _mean(pass_hat),
            "answer_pass_hat_k_se": _standard_error(pass_hat),
            "cited_source_overlap": _mean([_pairwise_jaccard(
                [set(s.get("cited_sources") or ()) for s in r]) for r in repeated_runs]),
        }
    return result


def _pairwise_jaccard(sets: list[set[str]]) -> float | None:
    """Mean Jaccard over every pair of sets, leaving out pairs that are both empty."""
    pairs = [len(a & b) / len(a | b) for i, a in enumerate(sets) for b in sets[i + 1:] if a | b]
    return _mean(pairs)


def _quote_holds(run: Run, item: dict[str, Any], texts: dict[str, str]) -> bool:
    """Whether the stored document still has this quote at the recorded offsets."""
    doc_id = item["doc_id"]
    if doc_id not in texts:
        try:
            texts[doc_id] = run.document_text(doc_id)
        except (RunError, OSError):
            texts[doc_id] = ""
    return bool(item["quote"]) and texts[doc_id][item["start"]:item["end"]] == item["quote"]


def _share(part: int | None, whole: int) -> float | None:
    """part / whole rounded to three places, or None when either is missing."""
    return round(part / whole, 3) if whole and part is not None else None


def _mean(values: list[Any]) -> float | None:
    """Mean of the values that are present; True counts as 1."""
    known = [float(v) for v in values if v is not None]
    return round(sum(known) / len(known), 3) if known else None


def _standard_error(values: list[float]) -> float | None:
    """Standard error of the mean (sample deviation / sqrt n), or None below two values."""
    return round(statistics.stdev(values) / math.sqrt(len(values)), 3) if len(values) > 1 else None


# Calls that add evidence to the ledger. A rejected quote raises before the trace is
# written, so every traced add_claim stored a claim.
_PROGRESS = frozenset({"add_claim", "record_verdict"})


def _longest_stall(entries: list[dict[str, Any]]) -> int:
    """Most consecutive traced calls that added no claim and no verdict.

    A long stretch is an agent acting without progress ("belief trapping", arXiv
    2610.01415), countable from the trace without a model. Search, fetch and read calls
    count towards it, so a stretch also grows while the host gathers sources; compare
    runs of one question rather than reading it as a threshold.
    """
    longest = current = 0
    for entry in entries:
        current = 0 if entry["tool"] in _PROGRESS else current + 1
        longest = max(longest, current)
    return longest


_DOC_ID = re.compile(r'"d(\d+)"')


def _answer_queried_first(run: Run, entries: list[dict[str, Any]], reference: str) -> bool | None:
    """Whether a traced query named the answer before any stored document contained it.

    Search agents often verify an answer they already guessed rather than find it
    (LiveBrowseComp, arXiv 2605.28721: over half of their queries come from internal
    hypotheses). A query carrying the answer while no stored text yet holds it is that
    guess, seen without a model. None without a reference answer, or when the question
    itself contains it. Only queries resnyn sees count (find_passages, search_past_runs,
    search_past_sources); the host's own web searches never reach the trace.
    """
    if not reference or reference in textutil.normalise(run.manifest["question"]):
        return None
    holding = set()
    for doc in run.ledger["documents"]:
        try:
            if reference in textutil.normalise(run.document_text(doc["id"])):
                holding.add(int(doc["id"][1:]))
        except (RunError, OSError, ValueError):
            continue
    # Ids are handed out in order, so a result naming dN means d1..dN were stored by then.
    # ponytail: an add_files result lists at most 20 handles; a later result naming a
    # higher id catches up.
    stored = 0
    for entry in entries:
        stored = max([stored, *map(int, _DOC_ID.findall(json.dumps(entry.get("result"))))])
        query = (entry.get("args") or {}).get("query")
        if (isinstance(query, str) and reference in textutil.normalise(query)
                and not any(n <= stored for n in holding)):
            return True
    return False


def _both_sides_cited(claims: list[dict[str, Any]], rendered: dict[str, Any] | None) -> float | None:
    """Share of recorded contradictions the report cites one side of that it cites both of.

    A report citing one side of a conflict the host itself recorded hides the conflict;
    contradiction transparency is one of the four measures of the Auditable Autonomous
    Research standard (arXiv 2602.13855). None for an unfinished run, or when the report
    cites neither side of any recorded `contradicts` link.
    """
    if not rendered:
        return None
    cited = {c["id"] for c in rendered["cited_claims"]}
    pairs = {frozenset((c["id"], other)) for c in claims for other in c.get("contradicts", [])}
    seen = [len(p & cited) for p in pairs if p & cited]
    return _share(sum(1 for n in seen if n == 2), len(seen))


def _number(value: Any) -> float:
    """A trace timing as a number; 0 for anything else."""
    return float(value) if isinstance(value, (int, float)) else 0.0


def _seconds(start: Any, end: Any) -> float | None:
    """Seconds between two ISO timestamps, or None when either is missing or malformed."""
    try:
        return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()
    except (TypeError, ValueError):
        return None


# An arXiv id, new style (2605.21482) or old (hep-th/9901001), in a link, as
# "arXiv:<id>" or inside arXiv's own DOI; the version and a .pdf ending are left out.
_ARXIV = re.compile(r"(?:^arxiv:|(?:^|\.)arxiv\.org/(?:abs|pdf|html)/|^10\.48550/arxiv\.)"
                    r"([a-z-]+(?:\.[a-z]{2})?/\d{7}|\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?$")
_DOI = re.compile(r"^(?:doi:|(?:dx\.)?doi\.org/)?(10\.\d{4,9}/\S+)$")


def _source_key(url: str) -> str:
    """What a gold source and a stored document are matched by.

    An arXiv paper is its id whichever page was read (abs, pdf, html, any version, or its
    DOI), a DOI is itself however it is written (doi.org link, "doi:" or bare), and any
    other URL loses scheme, www, fragment and trailing slash.
    """
    key = re.sub(r"^[a-z]+://(www\.)?", "", url.strip().lower()).split("#")[0].rstrip("/")
    doi = _DOI.match(key)
    arxiv = _ARXIV.search(doi[1] if doi else key.split("?")[0])
    if arxiv:
        return f"arxiv:{arxiv[1]}"
    return f"doi:{doi[1]}" if doi else key


def _document_keys(documents: Iterable[dict[str, Any]]) -> set[str]:
    """Match keys of stored documents: each one's URL, and its DOI when fetch found one.

    The DOI lets a gold DOI match the publisher's landing page the host actually read.
    """
    keys: set[str] = set()
    for d in documents:
        keys.add(_source_key(d["url"]))
        if d.get("doi"):
            keys.add(_source_key(d["doi"]))
    return keys
