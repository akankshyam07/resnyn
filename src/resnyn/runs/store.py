"""Run directories and the evidence ledger.

A run is one research question. Its directory holds everything needed to inspect or
audit it later:

    <RUNS_DIR>/<run_id>/
        manifest.json         question, playbook, status, timestamps
        trace.jsonl           append-only log of every tool call against the run
        ledger.json           outline, documents, passages, claims, verdicts, open questions
        documents/<id>.txt    full text of every stored source (never truncated)
        report.md / .json     written by finish_run

The ledger is small (metadata and offsets only), so it is rewritten atomically on each
change; document text lives in separate files.
"""

import hashlib
import json
import os
import re
import threading
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from resnyn import config
from resnyn.runs import text as textutil

NEAR_DUPLICATE_THRESHOLD = 0.6
VERDICTS = ("supported", "partial", "unsupported")
# check_sufficiency defaults: a section is thin with fewer supported claims or sources.
MIN_SECTION_CLAIMS = 2
MIN_SECTION_SOURCES = 2

_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
_open_runs: dict[str, "Run"] = {}
_open_runs_lock = threading.Lock()


class RunError(ValueError):
    """A tool was called with arguments the run can't accept; the message says why."""


def _now() -> str:
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str, limit: int = 40) -> str:
    """Filesystem-safe lowercase slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:limit].rstrip("-") or "run"


def runs_dir() -> Path:
    """Directory that holds all runs, created on demand."""
    path = Path(config.RUNS_DIR).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write_json_atomic(path: Path, data: Any) -> None:
    """Write JSON via a temp file and rename, so a crash never leaves half a file."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class Run:
    """One research run: its directory, trace and evidence ledger."""

    def __init__(self, path: Path) -> None:
        """Load an existing run directory."""
        self.path = path
        self.id = path.name
        self.lock = threading.RLock()
        self.manifest: dict[str, Any] = json.loads((path / "manifest.json").read_text("utf-8"))
        self.ledger: dict[str, Any] = json.loads((path / "ledger.json").read_text("utf-8"))
        self._shingles: dict[str, set[int]] = {}

    # ── lifecycle ────────────────────────────────────────────────────────────

    @classmethod
    def create(cls, question: str, playbook: str, constraints: list[str] | None = None,
               root: Path | None = None, host: dict[str, str] | None = None,
               profile: str = "") -> "Run":
        """Create a new run directory for `question`.

        `constraints` are the user's hard requirements (date range, region, source types…);
        they are stored so every verdict and the final report can be checked against them.
        A run created under an explicit `root` (replay's scratch directory) is not
        registered, so Run.open never returns it in place of a real run with the same id.
        `host` is the MCP client's own name and version (and the model it was asked to
        use, when known), kept so runs can be compared by the agent that drove them.
        `profile` names the report profile finish_run checks the section headings against.
        """
        question = question.strip()
        if not question:
            raise RunError("question must not be empty")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        base = f"{stamp}-{_slug(question)}"
        registered = root is None
        root = root or runs_dir()
        run_id, n = base, 1
        while (root / run_id).exists():
            n += 1
            run_id = f"{base}-{n}"
        path = root / run_id
        (path / "documents").mkdir(parents=True)
        manifest = {
            "run_id": run_id,
            "question": question,
            "playbook": playbook,
            "profile": profile,
            "constraints": [c.strip() for c in constraints or [] if c.strip()],
            "status": "open",
            "created_at": _now(),
            "finished_at": None,
            "resnyn_version": _version(),
            "host": host,
        }
        _write_json_atomic(path / "manifest.json", manifest)
        _write_json_atomic(path / "ledger.json", {
            "outline": [], "documents": [], "passages": [], "claims": [], "open_questions": [],
        })
        run = cls(path)
        if registered:
            with _open_runs_lock:
                _open_runs[run_id] = run
        return run

    @classmethod
    def open(cls, run_id: str) -> "Run":
        """Return the run with this id, loading it from disk if needed."""
        if not _RUN_ID.match(run_id or ""):
            raise RunError(f"invalid run_id {run_id!r}")
        with _open_runs_lock:
            run = _open_runs.get(run_id)
            if run is None:
                path = runs_dir() / run_id
                if not (path / "manifest.json").exists():
                    raise RunError(f"no run named {run_id!r}; call start_run or list_runs")
                run = cls(path)
                _open_runs[run_id] = run
            return run

    def save(self) -> None:
        """Persist the ledger and manifest."""
        with self.lock:
            _write_json_atomic(self.path / "ledger.json", self.ledger)
            _write_json_atomic(self.path / "manifest.json", self.manifest)

    def trace(self, tool: str, args: dict[str, Any], result: Any, started: float) -> None:
        """Append one tool call to trace.jsonl.

        Arguments are kept in full, because `resnyn replay` re-drives the run from them;
        only results are shortened.
        """
        entry = {
            "ts": _now(),
            "tool": tool,
            "args": args,
            "result": _clip(result),
            "ms": round((time.monotonic() - started) * 1000),
        }
        with self.lock, (self.path / "trace.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def trace_entries(self) -> list[dict[str, Any]]:
        """Parsed trace.jsonl entries in call order."""
        try:
            lines = (self.path / "trace.jsonl").read_text("utf-8").splitlines()
        except OSError:
            return []
        entries = []
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue  # a torn last line from a crashed run shouldn't hide the rest
            if isinstance(entry, dict) and isinstance(entry.get("tool"), str):
                entries.append(entry)
        return entries

    # ── outline ─────────────────────────────────────────────────────────────

    def set_outline(self, sections: list[dict[str, str]]) -> list[dict[str, str]]:
        """Replace the outline: [{"id", "heading", "question"}]. Claims attach to sections."""
        outline = []
        seen: set[str] = set()
        for n, section in enumerate(sections, 1):
            section_id = (section.get("id") or f"s{n}").strip()
            heading = (section.get("heading") or "").strip()
            if not heading:
                raise RunError(f"outline section {section_id} needs a heading")
            if section_id in seen:
                raise RunError(f"duplicate outline section id {section_id!r}")
            seen.add(section_id)
            outline.append({
                "id": section_id,
                "heading": heading,
                "question": (section.get("question") or "").strip(),
            })
        with self.lock:
            self._require_open()
            self.ledger["outline"] = outline
            self.save()
        return outline

    def _require_section(self, section_id: str) -> None:
        """Reject a section id that isn't in the outline."""
        if section_id not in {s["id"] for s in self.ledger["outline"]}:
            raise RunError(f"unknown section {section_id!r}; call set_outline first")

    def sufficiency(
        self, min_claims: int = MIN_SECTION_CLAIMS, min_sources: int = MIN_SECTION_SOURCES
    ) -> dict[str, Any]:
        """Per outline section: supported claims and independent sources, and whether it's thin.

        Deterministic stand-in for "is the research done?": a section is ready only when it
        has enough host-verified claims drawn from enough independent documents.
        """
        sections = []
        for section in self.ledger["outline"]:
            claims = [c for c in self.ledger["claims"] if c.get("section") == section["id"]]
            supported = [c for c in claims if c["verdict"] == "supported"]
            sources = self._independent_docs([e for c in supported for e in c["evidence"]])
            stances = sorted({c["stance"] for c in claims if c.get("stance")})
            missing = []
            if len(supported) < min_claims:
                missing.append(f"{len(supported)}/{min_claims} supported claims")
            if len(sources) < min_sources:
                missing.append(f"{len(sources)}/{min_sources} independent sources")
            unjudged = sum(1 for c in claims if c["verdict"] is None)
            if unjudged:
                missing.append(f"{unjudged} claims still need a verdict")
            sections.append({
                "id": section["id"],
                "heading": section["heading"],
                "claims": len(claims),
                "supported_claims": len(supported),
                "independent_sources": len(sources),
                "stances": stances,
                "ready": not missing,
                "missing": missing,
            })
        unassigned = sum(1 for c in self.ledger["claims"] if not c.get("section"))
        return {
            "ready": bool(sections) and all(s["ready"] for s in sections),
            "sections": sections,
            "claims_without_section": unassigned,
            "open_questions": len(self.ledger["open_questions"]),
            "note": "" if sections else "no outline yet; call set_outline",
        }

    def section_evidence(self, section_id: str) -> list[dict[str, Any]]:
        """Claims of one section with their quotes and sources, for writing that section."""
        self._require_section(section_id)
        out = []
        for c in self.ledger["claims"]:
            if c.get("section") != section_id:
                continue
            evidence = [
                {**e, "url": self.document(e["doc_id"])["url"],
                 "title": self.document(e["doc_id"])["title"]}
                for e in c["evidence"]
            ]
            out.append({**c, "evidence": evidence})
        return out

    # ── documents & passages ────────────────────────────────────────────────

    def add_document(
        self, url: str, title: str, text: str, origin: str, meta: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Store a source document, split it into passages, and flag duplicates.

        An exact duplicate (same normalised text) returns the existing document instead of
        storing a second copy. A near duplicate (e.g. a syndicated article) is stored but
        marked, so it isn't counted as independent corroboration.
        """
        text = text.strip()
        if not text:
            raise RunError("document text is empty")
        digest = hashlib.sha256(textutil.normalise(text).encode()).hexdigest()
        with self.lock:
            self._require_open()
            for doc in self.ledger["documents"]:
                if doc["sha256"] == digest:
                    return {**doc, "duplicate_of": doc["id"]}

            doc_id = f"d{len(self.ledger['documents']) + 1}"
            shingles = textutil.shingles(text)
            near = self._near_duplicate(shingles)
            self._shingles[doc_id] = shingles
            (self.path / "documents" / f"{doc_id}.txt").write_text(text, encoding="utf-8")

            spans = textutil.split_passages(text)
            for n, (start, end) in enumerate(spans, 1):
                self.ledger["passages"].append(
                    {"id": f"{doc_id}:p{n}", "doc_id": doc_id, "start": start, "end": end}
                )
            doc = {
                "id": doc_id,
                "url": url,
                "title": title,
                "origin": origin,
                "fetched_at": _now(),
                "chars": len(text),
                "passages": len(spans),
                "sha256": digest,
                "near_duplicate_of": near,
                **(meta or {}),
            }
            self.ledger["documents"].append(doc)
            self.save()
            return doc

    def _near_duplicate(self, shingles: set[int]) -> str | None:
        """Return the id of an existing document whose text largely overlaps, if any."""
        # ponytail: pairwise Jaccard is O(docs); fine for hundreds of docs per run,
        # switch to MinHash/LSH if runs reach thousands.
        for doc in self.ledger["documents"]:
            other = self._shingles.get(doc["id"])
            if other is None:
                other = textutil.shingles(self.document_text(doc["id"]))
                self._shingles[doc["id"]] = other
            if textutil.jaccard(shingles, other) >= NEAR_DUPLICATE_THRESHOLD:
                return doc["id"]
        return None

    def document(self, doc_id: str) -> dict[str, Any]:
        """Ledger entry for a document id."""
        for doc in self.ledger["documents"]:
            if doc["id"] == doc_id:
                return doc
        raise RunError(f"unknown doc_id {doc_id!r}")

    def document_text(self, doc_id: str) -> str:
        """Full stored text of a document."""
        self.document(doc_id)
        return (self.path / "documents" / f"{doc_id}.txt").read_text(encoding="utf-8")

    def passage(self, passage_id: str) -> dict[str, Any]:
        """Ledger entry for a passage id."""
        for p in self.ledger["passages"]:
            if p["id"] == passage_id:
                return p
        raise RunError(f"unknown passage_id {passage_id!r}")

    def find_passages(
        self, query: str, doc_ids: list[str] | None = None, limit: int = 8, exact: bool = False
    ) -> list[dict[str, Any]]:
        """Rank stored passages against `query` with BM25 and return the best `limit`.

        With `exact`, return instead the passages that contain `query` as a phrase (folded
        the way add_claim folds quotes), in document order, scored by occurrence count. A
        phrase that straddles two passages is not found.
        """
        wanted = set(doc_ids) if doc_ids else None
        if wanted:
            for doc_id in wanted:
                self.document(doc_id)
        passages = [
            p for p in self.ledger["passages"] if wanted is None or p["doc_id"] in wanted
        ]
        texts_by_doc: dict[str, str] = {}
        bodies = []
        for p in passages:
            if p["doc_id"] not in texts_by_doc:
                texts_by_doc[p["doc_id"]] = self.document_text(p["doc_id"])
            bodies.append(texts_by_doc[p["doc_id"]][p["start"]:p["end"]])
        if exact:
            phrase = textutil.normalise(query)
            if not phrase:
                raise RunError("query must not be empty")
            counts = ((i, textutil.normalise(body).count(phrase)) for i, body in enumerate(bodies))
            ranked = [(i, float(n)) for i, n in counts if n]
        else:
            ranked = textutil.bm25_rank(query, bodies)
        ranked = ranked[: max(1, min(limit, 50))]
        return [
            {**passages[i], "score": round(score, 3), "text": bodies[i]} for i, score in ranked
        ]

    # ── claims ──────────────────────────────────────────────────────────────

    def add_claim(
        self,
        claim: str,
        evidence: list[dict[str, str]],
        section: str = "",
        verifiable: bool = True,
        stance: str = "",
        contradicts: list[str] | None = None,
    ) -> dict[str, Any]:
        """Record a claim backed by verbatim quotes.

        Each evidence item is {"passage_id" or "doc_id", "quote"}. Every quote must occur in
        its source (after folding case, typography and whitespace) or the claim is rejected,
        so a claim can never cite text the source doesn't contain, nor a source that hasn't
        been stored yet.
        """
        claim = claim.strip()
        if not claim:
            raise RunError("claim must not be empty")
        if not evidence:
            raise RunError("a claim needs at least one evidence quote")
        checked: list[dict[str, Any]] = []
        failures: list[str] = []
        with self.lock:
            self._require_open()
            if section:
                self._require_section(section)
            for other in contradicts or []:
                self.claim(other)
            for item in evidence:
                checked_item, error = self._check_evidence(item)
                if error:
                    failures.append(error)
                else:
                    checked.append(checked_item)
            if failures:
                raise RunError("claim rejected: " + "; ".join(failures))
            entry = {
                "id": f"c{len(self.ledger['claims']) + 1}",
                "text": claim,
                "evidence": checked,
                "independent_sources": len(self._independent_docs(checked)),
                "section": section,
                "verifiable": verifiable,
                "stance": stance.strip(),
                "contradicts": list(contradicts or []),
                "verdict": None,
                "verdict_note": "",
                "created_at": _now(),
            }
            self.ledger["claims"].append(entry)
            self.save()
            return entry

    def _check_evidence(self, item: dict[str, str]) -> tuple[dict[str, Any], str | None]:
        """Validate one evidence quote; return (checked entry, error or None)."""
        quote = (item.get("quote") or "").strip()
        passage_id = item.get("passage_id") or ""
        doc_id = item.get("doc_id") or (passage_id.split(":")[0] if passage_id else "")
        label = passage_id or doc_id or "?"
        if not doc_id:
            return {}, "evidence needs a passage_id or doc_id"
        if len(quote.split()) < textutil.MIN_QUOTE_WORDS:
            return {}, f"{label}: quote must be at least {textutil.MIN_QUOTE_WORDS} words"
        try:
            doc_text = self.document_text(doc_id)
        except RunError as exc:
            return {}, str(exc)
        found = textutil.locate_quote(doc_text, quote)
        if found is None:
            return {}, f"{label}: quote not found in source text (copy it verbatim)"
        match, start, end = found
        containing = self._passage_at(doc_id, start)
        return {
            "doc_id": doc_id,
            "passage_id": containing,
            "quote": doc_text[start:end],
            "start": start,
            "end": end,
            "match": match,
        }, None

    def _passage_at(self, doc_id: str, offset: int) -> str | None:
        """Id of the passage of `doc_id` containing character `offset`."""
        for p in self.ledger["passages"]:
            if p["doc_id"] == doc_id and p["start"] <= offset < p["end"]:
                return p["id"]
        return None

    def _independent_docs(self, evidence: list[dict[str, Any]]) -> set[str]:
        """Cited documents, collapsing near-duplicates onto their original."""
        roots = set()
        for item in evidence:
            doc = self.document(item["doc_id"])
            roots.add(doc.get("near_duplicate_of") or doc["id"])
        return roots

    def claim(self, claim_id: str) -> dict[str, Any]:
        """Ledger entry for a claim id."""
        for c in self.ledger["claims"]:
            if c["id"] == claim_id:
                return c
        raise RunError(f"unknown claim_id {claim_id!r}")

    def record_verdict(self, claim_id: str, verdict: str, note: str) -> dict[str, Any]:
        """Store the host agent's judgement of whether the quotes support the claim."""
        if verdict not in VERDICTS:
            raise RunError(f"verdict must be one of {', '.join(VERDICTS)}")
        with self.lock:
            self._require_open()
            entry = self.claim(claim_id)
            entry["verdict"] = verdict
            entry["verdict_note"] = note.strip()
            self.save()
            return entry

    def add_open_question(self, question: str, reason: str) -> dict[str, Any]:
        """Record a gap the research could not close."""
        question = question.strip()
        if not question:
            raise RunError("question must not be empty")
        with self.lock:
            self._require_open()
            entry = {
                "id": f"q{len(self.ledger['open_questions']) + 1}",
                "question": question,
                "reason": reason.strip(),
            }
            self.ledger["open_questions"].append(entry)
            self.save()
            return entry

    # ── summaries ───────────────────────────────────────────────────────────

    def stats(self) -> dict[str, Any]:
        """Counts and ledger-derived quality metrics for the run.

        support_rate is the supported share of judged, verifiable claims (the precision
        side of SAFE's F1@K, and DeepTRACE's inverse "unsupported statements" share).
        uncited_documents counts stored sources no claim uses.
        """
        claims = self.ledger["claims"]
        docs = self.ledger["documents"]
        verdicts = {v: sum(1 for c in claims if c["verdict"] == v) for v in VERDICTS}
        judged = [c for c in claims if c["verdict"] and c.get("verifiable", True)]
        cited = {e["doc_id"] for c in claims for e in c["evidence"]}
        return {
            "support_rate": (
                round(sum(c["verdict"] == "supported" for c in judged) / len(judged), 3)
                if judged else None
            ),
            "uncited_documents": sum(1 for d in docs if d["id"] not in cited),
            "contradictions": sum(len(c.get("contradicts", [])) for c in claims),
            "documents": len(docs),
            "independent_documents": sum(1 for d in docs if not d.get("near_duplicate_of")),
            "domains": len({_domain(d["url"]) for d in docs if d["url"]}),
            "passages": len(self.ledger["passages"]),
            "claims": len(claims),
            "claims_unjudged": sum(1 for c in claims if c["verdict"] is None),
            "claims_single_source": sum(1 for c in claims if c["independent_sources"] < 2),
            **{f"claims_{v}": n for v, n in verdicts.items()},
            "open_questions": len(self.ledger["open_questions"]),
        }

    def _require_open(self) -> None:
        """Refuse to change a finished run."""
        if self.manifest["status"] != "open":
            raise RunError(f"run {self.id} is {self.manifest['status']}; start a new run")


def count_runs() -> int:
    """How many runs the runs directory holds."""
    return sum(1 for path in runs_dir().iterdir() if (path / "manifest.json").exists())


def list_runs(limit: int = 20) -> list[dict[str, Any]]:
    """Most recent runs first, with their question and status."""
    out = []
    for path in sorted(runs_dir().iterdir(), reverse=True):
        manifest = path / "manifest.json"
        if not manifest.exists():
            continue
        try:
            data = json.loads(manifest.read_text("utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        out.append({k: data.get(k) for k in ("run_id", "question", "status", "created_at")})
        if len(out) >= limit:
            break
    return out


def search_past_claims(query: str, exclude: str = "", limit: int = 8) -> list[dict[str, Any]]:
    """Rank the judged-true claims of finished runs against `query` with BM25.

    Only claims a host marked supported or partial are searched: the reusable part of an
    old run is what it verified, not its prose. Each hit carries the quotes and source URLs,
    so the host can fetch the source into its own run (a cache hit) and re-add the claim,
    whose quotes are then checked again against that run's stored text.
    """
    candidates: list[dict[str, Any]] = []
    for path, manifest, ledger in _finished_runs(exclude):
        docs = {d["id"]: d for d in ledger.get("documents", [])}
        for c in ledger.get("claims", []):
            if c.get("verdict") not in ("supported", "partial"):
                continue
            candidates.append({
                "run_id": path.name,
                "question": manifest.get("question", ""),
                "claim_id": c["id"],
                "text": c["text"],
                "verdict": c["verdict"],
                "evidence": [
                    {"url": docs.get(e["doc_id"], {}).get("url", ""),
                     "title": docs.get(e["doc_id"], {}).get("title", ""),
                     "quote": e["quote"]}
                    for e in c["evidence"]
                ],
            })
    bodies = [c["text"] + "\n" + "\n".join(e["quote"] for e in c["evidence"])
              for c in candidates]
    ranked = textutil.bm25_rank(query, bodies)[: max(1, min(limit, 50))]
    return [{**candidates[i], "score": round(score, 3)} for i, score in ranked]


def search_past_passages(query: str, exclude: str = "", limit: int = 8) -> list[dict[str, Any]]:
    """Rank the passages of every document finished runs stored against `query` with BM25.

    Reaches what search_past_claims can't: sources a past run read but never cited. One
    hit per URL (its best passage, from the newest run holding it), so a source stored by
    several runs isn't returned several times. The host fetches the URL into its own run
    before citing it; nothing is copied between runs.
    """
    candidates: list[dict[str, Any]] = []
    bodies: list[str] = []
    for path, manifest, ledger in _finished_runs(exclude):
        docs = {d["id"]: d for d in ledger.get("documents", [])}
        texts: dict[str, str] = {}
        for p in ledger.get("passages", []):
            doc = docs.get(p["doc_id"])
            if doc is None:
                continue
            if p["doc_id"] not in texts:
                try:
                    texts[p["doc_id"]] = (
                        path / "documents" / f"{p['doc_id']}.txt").read_text("utf-8")
                except OSError:
                    texts[p["doc_id"]] = ""
            body = texts[p["doc_id"]][p["start"]:p["end"]]
            if not body:
                continue
            candidates.append({
                "run_id": path.name,
                "question": manifest.get("question", ""),
                "url": doc.get("url", ""),
                "title": doc.get("title", ""),
                "passage_id": p["id"],
                "text": body,
            })
            bodies.append(body)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, score in textutil.bm25_rank(query, bodies):
        hit = candidates[i]
        if hit["url"] in seen:
            continue
        seen.add(hit["url"])
        out.append({**hit, "score": round(score, 3)})
        if len(out) >= max(1, min(limit, 50)):
            break
    return out


def _finished_runs(
    exclude: str = "",
) -> Iterator[tuple[Path, dict[str, Any], dict[str, Any]]]:
    """Yield (path, manifest, ledger) for each finished run, newest first, except `exclude`."""
    # ponytail: rescans every finished run per call (O(all claims / passages)); fine for
    # hundreds of runs, keep a BM25 index file under runs_dir if that stops being true.
    for path in sorted(runs_dir().iterdir(), reverse=True):
        if path.name == exclude:
            continue
        try:
            manifest = json.loads((path / "manifest.json").read_text("utf-8"))
            if manifest.get("status") != "finished":
                continue
            ledger = json.loads((path / "ledger.json").read_text("utf-8"))
        except (OSError, ValueError):
            continue  # not a run directory, or a damaged one; skip rather than fail the search
        yield path, manifest, ledger


def _domain(url: str) -> str:
    """Host part of a URL, without a leading www."""
    host = re.sub(r"^[a-z]+://", "", url.lower()).split("/")[0]
    return host.removeprefix("www.")


def _clip(value: Any, limit: int = 400) -> Any:
    """Shorten long strings inside a trace entry so the trace stays readable."""
    if isinstance(value, str):
        return value if len(value) <= limit else value[:limit] + f"… [{len(value)} chars]"
    if isinstance(value, dict):
        return {k: _clip(v, limit) for k, v in value.items()}
    if isinstance(value, list):
        return [_clip(v, limit) for v in value[:20]]
    return value


def _version() -> str:
    """Installed resnyn version."""
    from resnyn import __version__

    return __version__
