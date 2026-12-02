"""FastMCP server — research-run tools, evidence ledger, playbooks, doctor and history.

resnyn makes no model calls: the host agent (Claude Code, Codex, ...) does all the
reasoning. resnyn stores sources, checks quotes, keeps the ledger and renders reports.
"""

import importlib.util
import logging
import os
import time
from pathlib import Path
from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError

from resnyn import config
from resnyn.agent.sanitize import sanitize_title, wrap_untrusted
from resnyn.runs import profiles, report, store
from resnyn.runs.playbooks import PLAYBOOKS, playbook_text
from resnyn.runs.results import (
    AddFilesResult,
    Claim,
    DoctorResult,
    DocumentHandle,
    FinishResult,
    HistoryEntry,
    OpenQuestion,
    OutlineSection,
    PassageHit,
    PastClaim,
    PastPassage,
    RunState,
    RunSummary,
    SectionClaim,
    StartRunResult,
    SufficiencyResult,
    WebResult,
)
from resnyn.runs.store import Run, RunError
from resnyn.sources import cache, local, scholarly
from resnyn.sources import fetch as fetch_source
from resnyn.tools import web_search

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

mcp = FastMCP("resnyn")

SKILL_DIR = Path(__file__).parent / "skills" / "resnyn-research"


def _serve_skill(server: FastMCP) -> str:
    """Serve the host skill as skill://resnyn-research/SKILL.md; return how it is served.

    fastmcp >= 4.2 implements the MCP Skills extension (SEP-2640: skills/list and
    skills/get on protocol 2026-07-28). fastmcp 3 to 4.1 only expose the files as
    resources. Older releases have neither, and the server runs without the skill.
    """
    try:
        from fastmcp.skills import Skill
        from fastmcp.skills.provider import SkillCatalogProvider
    except ImportError:
        try:
            from fastmcp.server.providers.skills import SkillProvider
        except ImportError:
            return "none"
        server.add_provider(SkillProvider(SKILL_DIR))
        return "resources"
    server.add_provider(SkillCatalogProvider([Skill.from_directory(SKILL_DIR)]))
    return "extension"


SKILL_SERVING = _serve_skill(mcp)

# doctor's line for each SKILL_SERVING value.
_SKILL_CHECKS = {
    "extension": "ok — MCP Skills extension (skills/list, skills/get) and skill:// resources",
    "resources": "ok — skill:// resources only; fastmcp 4.2+ adds skills/list (SEP-2640)",
    "none": "skipped — fastmcp before 3 cannot serve skill://; copy src/resnyn/skills/ instead",
}

# Optional extras and the top-level modules that prove each one is installed.
_EXTRAS: dict[str, tuple[str, ...]] = {
    "search": ("tavily", "firecrawl"),
    "video": ("googleapiclient", "youtube_transcript_api", "yt_dlp"),
    "docx": ("docx",),
    "notion": ("notion_client",),
    "diagrams": ("diagrams", "graphviz"),
    "memory": ("chromadb",),
    "pdf": ("pypdf",),
    "extract": ("trafilatura",),
}


def _is_installed(module: str) -> bool:
    """Return True if a top-level module can be imported, without importing it."""
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _extra_installed(extra: str) -> bool:
    """Return True if every module backing an optional extra is importable."""
    return all(_is_installed(m) for m in _EXTRAS[extra])


@mcp.tool()
def doctor() -> DoctorResult:
    """
    Validate the current configuration and report what is working.

    Checks optional search API keys, memory, the output and run directories, the fetch cache, and
    which optional extras are installed. resnyn makes no model calls, so there are no model checks.
    Returns a per-check status, the installed extras, and a top-level 'ready' flag.

    Returns:
        {
            "checks": {
                "tavily":            "ok" | "skipped — TAVILY_API_KEY not set",
                "firecrawl":         "ok" | "skipped — FIRECRAWL_API_KEY not set",
                "youtube":           "ok" | "skipped — YOUTUBE_API_KEY not set",
                "memory":            "ok — N past runs found"
                                     | "skipped — install resnyn[memory]" | "error: <reason>",
                "output_dir":        "ok — <path>" | "error: <reason>",
                "runs_dir":          "ok — <path> (N run[s])" | "error: <reason>",
                "fetch_cache":       "ok — <path> (N pages[, offline])" | "error: <reason>",
                "skill":             "ok — <how skill://resnyn-research/SKILL.md is served>"
                                     | "skipped — <why the skill is not served>",
            },
            "extras": {"search": bool, "video": bool, "docx": bool, "notion": bool,
                       "diagrams": bool, "memory": bool, "pdf": bool, "extract": bool},
            "ready": bool,              # True only if all non-skipped checks pass
        }
    """
    checks: dict[str, str] = {}

    # ── Search APIs ──────────────────────────────────────────────────────────
    checks["tavily"] = (
        "ok" if config.TAVILY_API_KEY else "skipped — TAVILY_API_KEY not set"
    )
    checks["firecrawl"] = (
        "ok" if config.FIRECRAWL_API_KEY else "skipped — FIRECRAWL_API_KEY not set"
    )
    checks["youtube"] = (
        "ok" if config.YOUTUBE_API_KEY else "skipped — YOUTUBE_API_KEY not set"
    )

    # ── Memory ───────────────────────────────────────────────────────────────
    if not _extra_installed("memory"):
        checks["memory"] = "skipped — install resnyn[memory]"
    else:
        checks["memory"] = _memory_check()

    # ── Output directory ─────────────────────────────────────────────────────
    out_dir = os.path.abspath(config.DEFAULT_OUTPUT_DIR)
    try:
        os.makedirs(out_dir, exist_ok=True)
        checks["output_dir"] = f"ok — {out_dir}"
    except Exception as exc:
        checks["output_dir"] = f"error: {exc}"

    # ── Run directory ────────────────────────────────────────────────────────
    try:
        runs = store.count_runs()
        checks["runs_dir"] = f"ok — {store.runs_dir()} ({runs} run{'s' if runs != 1 else ''})"
    except OSError as exc:
        checks["runs_dir"] = f"error: {exc}"

    # ── Fetch cache ──────────────────────────────────────────────────────────
    try:
        checks["fetch_cache"] = (f"ok — {cache.cache_dir()} ({cache.count()} pages"
                                 f"{', offline' if config.OFFLINE else ''})")
    except OSError as exc:
        checks["fetch_cache"] = f"error: {exc}"

    # ── Host skill (set once at import by _serve_skill) ──────────────────────
    checks["skill"] = _SKILL_CHECKS[SKILL_SERVING]

    ready = all(
        v == "ok" or v.startswith("ok —") or v.startswith("skipped")
        for v in checks.values()
    )

    extras = {name: _extra_installed(name) for name in _EXTRAS}

    return {"checks": checks, "extras": extras, "ready": ready}


def _memory_check() -> str:
    """Open the memory store and report how many past runs it holds."""
    from resnyn.memory.store import ResearchMemory

    try:
        count = ResearchMemory()._collection.count()
        return f"ok — {count} past run{'s' if count != 1 else ''} found"
    except Exception as exc:
        return f"error: {exc}"


@mcp.tool()
def get_research_history(n: int = 10) -> list[HistoryEntry]:
    """
    Return the n most recent past research topics from memory.

    Useful for reviewing what has already been researched before starting a new run,
    or for finding a prior result to build on.

    Args:
        n: How many entries to return (default 10, max meaningful value ~100).

    Returns:
        List of {"topic": str, "timestamp": str, "summary": str} dicts, newest first.
        Returns an empty list if memory is empty or the memory extra is not installed.
    """
    if not _extra_installed("memory"):
        logger.info("get_research_history: memory extra not installed, returning []")
        return []
    from resnyn.memory.store import ResearchMemory

    return ResearchMemory().list_recent(n)


# ── Research runs ─────────────────────────────────────────────────────────────
# Every tool below takes an explicit run_id, logs itself to the run's trace.jsonl, and
# returns short handles (doc / passage / claim ids) instead of whole documents, so the
# host's context stays small and it can re-expand anything from the ledger later.

PREVIEW_CHARS = 600


def _require_online(tool: str) -> None:
    """Refuse a network-only tool in offline mode instead of letting it fail on a socket."""
    if config.OFFLINE:
        raise ToolError(f"{tool} needs the network, but RESNYN_OFFLINE is set. "
                        "fetch still serves cached pages.")


def _traced(run_id: str, tool: str, args: dict[str, Any], action: Any) -> Any:
    """Run `action(run)` against an open run, trace it, and turn RunError into ToolError."""
    started = time.monotonic()
    try:
        run = Run.open(run_id)
        result = action(run)
    except RunError as exc:
        raise ToolError(str(exc)) from exc
    run.trace(tool, args, result, started)
    return result


def _host(ctx: Context) -> dict[str, str] | None:
    """The MCP client's name and version as it announced them, or None if it gave none.

    "model" is added when RESNYN_HOST_MODEL is set: what the host was asked to use.
    """
    params = getattr(ctx.session, "client_params", None)
    # MCP SDK 2 (fastmcp 4) renamed clientInfo to client_info.
    info = getattr(params, "client_info", None) or getattr(params, "clientInfo", None)
    if info is None:
        return None
    # The client writes these itself; they are stored short and printed through _plain.
    host = {"name": sanitize_title(info.name or "")[:80],
            "version": sanitize_title(info.version or "")[:40]}
    # MCP clients don't announce their model; `resnyn bench --model` passes it by environment.
    if config.HOST_MODEL:
        host["model"] = sanitize_title(config.HOST_MODEL)[:80]
    return host


@mcp.tool()
def start_run(
    ctx: Context, question: str, playbook: str = "iterative",
    constraints: list[str] | None = None, profile: str = "",
) -> StartRunResult:
    """
    Start a research run and get the playbook to follow. Call this first.

    Args:
        question:    The research question, in the user's words.
        playbook:    iterative | survey | fact_check | literature_review | compare.
        constraints: The user's hard requirements, e.g. ["published after 2024",
                     "peer-reviewed only", "EU market"]. Checked when judging claims.
        profile:     Report shape: brief | literature_review | comparison |
                     fact_check | survey (legacy document shapes: prd | architecture |
                     security | frontend_spec | feature_ticket), or "none". Left empty,
                     the playbook's own (iterative: brief, compare: comparison, the
                     others: their namesake). finish_run warns about profile sections
                     the report lacks.

    Returns:
        {"run_id", "run_dir", "playbook": full instructions to follow, "profile":
         null or {"name", "description", "sections": [{"heading", "purpose"}]}}. Pass
        run_id to every later tool.
    """
    if playbook not in PLAYBOOKS:
        raise ToolError(f"unknown playbook {playbook!r}; choose from {', '.join(PLAYBOOKS)}")
    started = time.monotonic()
    chosen = "" if profile == "none" else profile or profiles.DEFAULTS[playbook]
    try:
        text = _playbook(playbook, chosen)
        run = Run.create(question, playbook, constraints, host=_host(ctx), profile=chosen)
    except (RunError, ValueError) as exc:
        raise ToolError(str(exc)) from exc
    result = {"run_id": run.id, "run_dir": str(run.path), "playbook": text,
              "profile": profiles.describe(chosen) if chosen else None}
    run.trace("start_run", {"question": question, "playbook": playbook,
                            "constraints": constraints, "profile": profile},
              {"run_id": run.id}, started)
    return result


def _playbook(name: str, profile: str) -> str:
    """Playbook text, with the report profile's section list appended when one is named."""
    text = playbook_text(name)
    return f"{text}\n{profiles.profile_text(profile)}" if profile else text


@mcp.tool()
def get_playbook(name: str = "iterative", profile: str = "") -> str:
    """
    Return a playbook's instructions (same text as the MCP prompt of that name).

    Args:
        name:    iterative | survey | fact_check | literature_review | compare.
        profile: A report profile (see start_run) whose section list to append; a run's
                 profile name is in get_run's manifest.
    """
    try:
        return _playbook(name, profile)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool()
def set_outline(run_id: str, sections: list[dict[str, str]]) -> list[OutlineSection]:
    """
    Set (or replace) the report outline. Each section is a sub-question to answer.

    Args:
        run_id:   From start_run.
        sections: [{"id": "s1", "heading": "...", "question": "..."}]; ids default to s1, s2…

    Returns:
        The stored outline: [{"id", "heading", "question"}].
    """
    return _traced(run_id, "set_outline", {"sections": sections},
                   lambda run: run.set_outline(sections))


@mcp.tool()
async def search_papers(
    query: str, source: str = "openalex", limit: int = 10
) -> list[scholarly.PaperResult]:
    """
    Search scholarly literature without an API key.

    Args:
        query:  Search terms.
        source: "openalex" (all fields, with citation counts) | "arxiv" (preprints) |
                "crossref" (DOI registry; best for exact titles and DOIs, abstracts often
                missing) | "semantic_scholar" (citation counts and open-access PDFs; its
                keyless tier is often rate limited, so try openalex first).
        limit:  Max results (1-50).

    Returns:
        [{"source", "title", "url", "pdf_url", "authors", "published", "abstract", "doi",
          "arxiv_id", "cited_by"}]. "cited_by" is null where unknown. Abstracts are untrusted third-party text.
        Use fetch(run_id, url or pdf_url) to store a paper in the run.
    """
    _require_online("search_papers")
    try:
        results = await scholarly.search(query, source, limit)
    except scholarly.SearchError as exc:
        raise ToolError(str(exc)) from exc
    for r in results:
        r["title"] = sanitize_title(r["title"])
        r["abstract"] = wrap_untrusted(r["abstract"], r["url"]) if r["abstract"] else ""
    return results


@mcp.tool()
async def search_web(query: str, max_results: int = 5) -> list[WebResult]:
    """
    Web search through Tavily. Needs TAVILY_API_KEY and the [search] extra; otherwise use
    your own web search tool and store pages with fetch or add_source.

    Returns:
        [{"url", "title", "content", "score"}] — content is an untrusted snippet.
    """
    _require_online("search_web")
    try:
        results = await web_search.search(query, max(1, min(max_results, 20)))
    except (ValueError, RuntimeError) as exc:
        raise ToolError(f"{exc}. Use your own web search, then fetch(run_id, url).") from exc
    return [
        {**r, "title": sanitize_title(r["title"]), "content": wrap_untrusted(r["content"], r["url"])}
        for r in results
    ]


def _document_handle(run: Run, doc: dict[str, Any]) -> DocumentHandle:
    """What fetch/add_source return: ids, flags and a short preview, never the whole text."""
    text = run.document_text(doc["id"])
    preview = text[:PREVIEW_CHARS] + ("…" if len(text) > PREVIEW_CHARS else "")
    return {
        "doc_id": doc["id"],
        "title": sanitize_title(doc["title"]),
        "url": doc["url"],
        "chars": doc["chars"],
        "passages": doc["passages"],
        "published": doc.get("published", ""),
        "duplicate_of": doc.get("duplicate_of"),
        "near_duplicate_of": doc.get("near_duplicate_of"),
        "cached_at": doc.get("cached_at", ""),
        "preview": wrap_untrusted(preview, doc["url"]),
    }


@mcp.tool()
async def fetch(run_id: str, url: str, refresh: bool = False) -> DocumentHandle:
    """
    Download a public web page or PDF, extract its text and store it in the run.

    Args:
        run_id:  From start_run.
        url:     Public http(s) URL. Private, local and metadata addresses are refused.
        refresh: Download again even if a recent copy is in the local fetch cache. Use it
                 when "cached_at" in an earlier result is too old for the question.

    Returns:
        {"doc_id", "title", "url", "chars", "passages", "published", "duplicate_of",
         "near_duplicate_of", "cached_at", "preview"}. "cached_at" is "" for a fresh
         download, else when the cached copy was downloaded. Use find_passages to read it.
    """
    started = time.monotonic()
    try:
        run = Run.open(run_id)
        page = await fetch_source.fetch(url, refresh=refresh)
        if not page["text"].strip():
            raise ToolError("no readable text at that URL (it may need JavaScript)")
        doc = run.add_document(page["url"], page["title"], page["text"], origin="fetch",
                               meta={"published": page["published"],
                                     "content_type": page["content_type"],
                                     "extractor": page["extractor"],
                                     "body_sha256": page.get("body_sha256", ""),
                                     "cached_at": page.get("cached_at", ""),
                                     **({"doi": page["doi"]} if "doi" in page else {})})
    except (RunError, fetch_source.FetchError) as exc:
        raise ToolError(f"fetch failed: {exc}") from exc
    result = _document_handle(run, doc)
    run.trace("fetch", {"url": url, "refresh": refresh}, {k: v for k, v in result.items() if k != "preview"}, started)
    return result


@mcp.tool()
def add_source(
    run_id: str, url: str, title: str, text: str, published: str = ""
) -> DocumentHandle:
    """
    Store text you obtained yourself (your own web fetch, a file, a pasted document).

    Args:
        run_id:    From start_run.
        url:       Where it came from (may be a file path or "" for pasted text).
        title:     Source title.
        text:      The full text, verbatim. Quotes will be checked against it.
        published: Publication date if known (YYYY-MM-DD).

    Returns:
        Same shape as fetch.
    """
    return _traced(
        run_id, "add_source",
        {"url": url, "title": title, "published": published, "chars": len(text)},
        lambda run: _document_handle(run, run.add_document(
            url, title, text, origin="host", meta={"published": published})),
    )


@mcp.tool()
def add_files(run_id: str, path: str) -> AddFilesResult:
    """
    Store local files as sources: one file, or every supported file under a folder.

    Args:
        run_id: From start_run.
        path:   A .txt, .md, .markdown, .rst, .tex, .html, .htm or .pdf file, or a folder
                (walked recursively; hidden entries and symlinks skipped, 200 files max).

    Returns:
        {"added": [same shape as fetch, url is a file:// URI],
         "skipped": [{"path", "reason"}], "truncated": bool}
    """
    def action(run: Run) -> dict[str, Any]:
        try:
            files, truncated = local.collect(path)
        except local.LocalError as exc:
            raise RunError(str(exc)) from exc
        added, skipped = [], []
        for file in files:
            try:
                page = local.read(file)
            except local.LocalError as exc:
                skipped.append({"path": str(file), "reason": str(exc)})
                continue
            if not page["text"].strip():
                skipped.append({"path": str(file), "reason": "no readable text"})
                continue
            doc = run.add_document(page["url"], page["title"], page["text"], origin="local",
                                   meta={"published": page["published"],
                                         "content_type": page["content_type"],
                                         "extractor": page["extractor"]})
            added.append(_document_handle(run, doc))
        if not added and not skipped:
            raise RunError(f"no supported files under {path}")
        return {"added": added, "skipped": skipped, "truncated": truncated}

    return _traced(run_id, "add_files", {"path": path}, action)


@mcp.tool()
def find_passages(
    run_id: str, query: str, doc_ids: list[str] | None = None, limit: int = 8,
    exact: bool = False,
) -> list[PassageHit]:
    """
    Find the passages in stored sources that best match a query (BM25 keyword ranking),
    or, with exact=true, every passage containing the query as a literal phrase.

    Args:
        run_id:  From start_run.
        query:   What you're looking for; use the words the source would use.
        doc_ids: Restrict to these documents (default: all in the run).
        limit:   Max passages (1-50).
        exact:   Match the query as a phrase (case, quotes, dashes and whitespace folded,
                 as add_claim does), in document order. Use it for numbers, names and
                 version strings that keyword ranking blurs, e.g. "4 ms at 95%".

    Returns:
        [{"id": "d2:p7", "doc_id", "start", "end", "score", "text"}]; with exact, score is
        the number of occurrences. Copy quotes for add_claim verbatim from "text".
    """
    def action(run: Run) -> list[dict[str, Any]]:
        hits = run.find_passages(query, doc_ids, limit, exact)
        return [{**h, "text": wrap_untrusted(h["text"], h["id"])} for h in hits]

    return _traced(
        run_id, "find_passages", {"query": query, "doc_ids": doc_ids, "exact": exact}, action)


@mcp.tool()
def add_claim(
    run_id: str,
    claim: str,
    evidence: list[dict[str, str]],
    section: str = "",
    verifiable: bool = True,
    stance: str = "",
    contradicts: list[str] | None = None,
) -> Claim:
    """
    Record one atomic claim with verbatim supporting quotes. Rejected if any quote isn't
    found in its source.

    Args:
        run_id:      From start_run.
        claim:       One checkable statement, in your words.
        evidence:    [{"passage_id": "d2:p7", "quote": "exact text"}] (or "doc_id"). 1-3 items.
        section:     Outline section id this claim belongs to.
        verifiable:  False for definitions, framing or opinion (excluded from support metrics).
        stance:      Optional tag, e.g. "for", "against", "for:pgvector".
        contradicts: Claim ids this claim conflicts with.

    Returns:
        {"id": "c4", "text", "evidence": [{"doc_id", "passage_id", "quote", "start", "end",
         "match": "exact" | "normalised"}], "independent_sources", "section", "verifiable",
         "stance", "contradicts", "verdict": null, "verdict_note", "created_at"}.
        Next: record_verdict.
    """
    return _traced(
        run_id, "add_claim",
        {"claim": claim, "evidence": evidence, "section": section, "verifiable": verifiable,
         "stance": stance, "contradicts": contradicts},
        lambda run: run.add_claim(claim, evidence, section, verifiable, stance, contradicts),
    )


@mcp.tool()
def record_verdict(run_id: str, claim_id: str, verdict: str, note: str = "") -> Claim:
    """
    Judge whether a claim's quotes establish it.

    Args:
        run_id:   From start_run.
        claim_id: e.g. "c4".
        verdict:  "supported" (quotes alone establish it and it meets the run's
                  constraints) | "partial" (needs an inference or caveat) | "unsupported".
        note:     Why, in one sentence.

    Returns:
        The claim (same shape as add_claim) with "verdict" and "verdict_note" set.
    """
    return _traced(run_id, "record_verdict",
                   {"claim_id": claim_id, "verdict": verdict, "note": note},
                   lambda run: run.record_verdict(claim_id, verdict, note))


@mcp.tool()
def add_open_question(run_id: str, question: str, reason: str = "") -> OpenQuestion:
    """
    Record something the research could not establish. It appears in the report instead
    of being filled with a guess.

    Returns:
        {"id": "q2", "question", "reason"}
    """
    return _traced(run_id, "add_open_question", {"question": question, "reason": reason},
                   lambda run: run.add_open_question(question, reason))


@mcp.tool()
def check_sufficiency(
    run_id: str, min_claims: int = 2, min_sources: int = 2
) -> SufficiencyResult:
    """
    Report, per outline section, whether there are enough supported claims from enough
    independent sources to write it. Call before writing; research the thin sections.

    Returns:
        {"ready", "sections": [{"id", "heading", "claims", "supported_claims",
         "independent_sources", "stances", "ready", "missing"}],
         "claims_without_section", "open_questions", "note"}. "missing" says what a
         section still needs.
    """
    return _traced(run_id, "check_sufficiency",
                   {"min_claims": min_claims, "min_sources": min_sources},
                   lambda run: run.sufficiency(min_claims, min_sources))


@mcp.tool()
def get_section_evidence(run_id: str, section: str) -> list[SectionClaim]:
    """
    Claims, verdicts and quotes for one outline section — everything needed to write it,
    without re-reading sources.

    Returns:
        [claim, same shape as add_claim, with "url" and "title" added to each evidence
         item]. Quotes are untrusted third-party text.
    """
    def action(run: Run) -> list[dict[str, Any]]:
        claims = run.section_evidence(section)
        for c in claims:
            for e in c["evidence"]:
                e["quote"] = wrap_untrusted(e["quote"], e["url"])
                e["title"] = sanitize_title(e["title"])
        return claims

    return _traced(run_id, "get_section_evidence", {"section": section}, action)


@mcp.tool()
def get_run(run_id: str) -> RunState:
    """
    Compact state of a run: question, constraints, outline, sources, claims with verdicts,
    open questions and stats. Use it to resume after context compaction.

    Returns:
        {"manifest": {"run_id", "question", "playbook", "constraints", "status", ...},
         "outline", "documents": [{"id", "title", "url", "published", "near_duplicate_of"}],
         "claims": [{"id", "text", "section", "verdict", "docs"}], "open_questions",
         "stats": {"support_rate", "claims", "claims_unjudged", "claims_single_source",
                   "uncited_documents", "contradictions", ...}}
    """
    def action(run: Run) -> dict[str, Any]:
        return {
            "manifest": run.manifest,
            "outline": run.ledger["outline"],
            "documents": [
                {k: d.get(k) for k in ("id", "title", "url", "published", "near_duplicate_of")}
                for d in run.ledger["documents"]
            ],
            "claims": [
                {"id": c["id"], "text": c["text"], "section": c.get("section"),
                 "verdict": c["verdict"],
                 "docs": sorted({e["doc_id"] for e in c["evidence"]})}
                for c in run.ledger["claims"]
            ],
            "open_questions": run.ledger["open_questions"],
            "stats": run.stats(),
        }

    started = time.monotonic()
    try:
        run = Run.open(run_id)
    except RunError as exc:
        raise ToolError(str(exc)) from exc
    result = action(run)
    run.trace("get_run", {}, {"stats": result["stats"]}, started)
    return result


@mcp.tool()
def list_runs(limit: int = 20) -> list[RunSummary]:
    """
    Recent research runs, newest first.

    Returns:
        [{"run_id", "question", "status": "open" | "finished", "created_at"}]
    """
    return store.list_runs(max(1, min(limit, 200)))


@mcp.tool()
def search_past_runs(query: str, run_id: str = "", limit: int = 8) -> list[PastClaim]:
    """
    Search the verified claims of finished runs, to reuse sources and findings.

    Only claims a past host judged supported or partial are searched (BM25 over the claim
    and its quotes). To reuse one, fetch its URL into this run (served from the fetch cache
    when fresh) and add_claim with the same quote; it is checked again here.

    Args:
        query:  What you're looking for.
        run_id: The current run, if any: excluded from the search, the call is traced, and
                hits whose sources this run already stores are marked "in_run".
        limit:  Max claims (1-50).

    Returns:
        [{"run_id", "question", "claim_id", "text", "verdict": "supported" | "partial",
          "evidence": [{"url", "title", "quote"}], "score",
          "in_run": bool}]  # true when every source is already stored in run_id
    """
    def action(run: Run | None) -> list[dict[str, Any]]:
        stored = {d["url"] for d in run.ledger["documents"]} if run else set()
        return [
            {**hit,
             "evidence": [{"url": e["url"], "title": sanitize_title(e["title"]),
                           "quote": wrap_untrusted(e["quote"], e["url"])}
                          for e in hit["evidence"]],
             "in_run": bool(stored) and all(e["url"] in stored for e in hit["evidence"])}
            for hit in store.search_past_claims(query, run_id, limit)
        ]

    if not run_id:
        return action(None)
    return _traced(run_id, "search_past_runs", {"query": query, "limit": limit}, action)


@mcp.tool()
def search_past_sources(
    query: str, run_id: str = "", limit: int = 8
) -> list[PastPassage]:
    """
    Search the stored text of every source finished runs read, cited or not.

    Complements search_past_runs, which sees only verified claims: this finds sources an
    earlier run stored but never quoted. One hit per URL, its best passage (BM25). To use
    one, fetch its URL into this run (served from the fetch cache when fresh), then
    find_passages and add_claim there as usual.

    Args:
        query:  What you're looking for; use the words the source would use.
        run_id: The current run, if any: excluded from the search, the call is traced, and
                hits whose URL this run already stores are marked "in_run".
        limit:  Max sources (1-50).

    Returns:
        [{"run_id", "question", "url", "title", "passage_id", "text", "score",
          "in_run": bool}]
    """
    def action(run: Run | None) -> list[dict[str, Any]]:
        stored = {d["url"] for d in run.ledger["documents"]} if run else set()
        return [
            {**hit, "title": sanitize_title(hit["title"]),
             "text": wrap_untrusted(hit["text"], hit["url"]),
             "in_run": hit["url"] in stored}
            for hit in store.search_past_passages(query, run_id, limit)
        ]

    if not run_id:
        return action(None)
    return _traced(run_id, "search_past_sources", {"query": query, "limit": limit}, action)


@mcp.tool()
def finish_run(
    run_id: str, title: str, sections: list[dict[str, str]], summary: str = "",
    dry_run: bool = False,
) -> FinishResult:
    """
    Render the final report and close the run.

    Args:
        run_id:   From start_run.
        title:    Report title.
        sections: [{"heading": "...", "body": "markdown citing claims as [c3] or [c1, c4]"}].
        summary:  2-4 sentence answer to the question, also citing claims.
        dry_run:  Check the draft without writing it or closing the run: same stats and
                  warnings, so uncited sentences and single-source sections can be fixed first.

    Returns:
        {"report_md", "report_json", "finished", "stats", "warnings"}. Show the user the
        path, the stats and every warning. A dry run returns empty paths and
        "finished": false.
    """
    return _traced(run_id, "finish_run",
                   {"title": title, "sections": len(sections), "dry_run": dry_run},
                   lambda run: report.render(run, title, sections, summary, dry_run))


def _register_playbook_prompts() -> None:
    """Expose each playbook as an MCP prompt (a slash command in Claude Code)."""
    for name, text in PLAYBOOKS.items():
        def prompt(question: str, _name: str = name) -> str:
            return (f"Research this question with resnyn, following the playbook below.\n\n"
                    f"Question: {question}\n\nCall start_run(question, playbook=\"{_name}\") "
                    f"first.\n\n{playbook_text(_name)}")
        mcp.prompt(name=name, description=text.splitlines()[0].lstrip("# "))(prompt)


_register_playbook_prompts()


def main() -> None:
    """Run the resnyn MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
