"""Executor — runs the iterative research loop and returns a raw bundle."""

import asyncio
import logging
from contextvars import ContextVar
from typing import Any

import config
from agent.json_utils import ParseError, parse_json_with_retry
from agent.sanitize import UNTRUSTED_PREAMBLE, sanitize_title, wrap_untrusted
from agent.schemas import GapAnalysis, RawBundle, ResearchPlan, RunUsage
from tools.deep_read import read_many as deep_read_many
from tools.url_safety import safe_source_url
from tools.video_search import search as video_search
from tools.video_summarize import summarize as video_summarize
from tools.web_search import search_many as web_search_many

# Per-run context vars — injected by the server, read anywhere in the call tree.
# ContextVar keeps concurrent runs isolated without any signature changes.
_run_usage: ContextVar[RunUsage | None] = ContextVar("_run_usage", default=None)
_run_ctx: ContextVar[Any] = ContextVar("_run_ctx", default=None)

logger = logging.getLogger(__name__)

_DEPTH_LIMITS = {"quick": 1, "deep": 3, "exhaustive": 5}
_HIGH_SCORE_THRESHOLD = 0.80

_GAP_SYSTEM_PROMPT = """\
You are an evidence-first research gap analyst. Given only collected external research \
material, identify what is still unclear, missing, or only shallowly covered.

Return ONLY valid JSON matching this schema exactly. No prose. No markdown fences.
{
  "gaps_found": ["gap1", "gap2"],
  "follow_up_queries": ["query1", "query2"],
  "satisfied": false
}

Set satisfied=true only if the collected external evidence thoroughly covers the topic \
with no significant gaps. Do not fill gaps with model knowledge or inferred facts. \
Use follow_up_queries only for targeted external searches that could resolve the gaps. \
Keep follow_up_queries specific and technical — not generic.
"""


# ── gap detection ─────────────────────────────────────────────────────────────

def _detect_gaps(
    bundle_snapshot: str, iteration: int, max_iterations: int, bundle: RawBundle
) -> GapAnalysis:
    """Ask nano to identify gaps in collected research and generate follow-up queries."""
    nano = config.get_nano_provider()
    user_msg = (
        f"Iteration {iteration} of {max_iterations}.\n\n"
        f"{UNTRUSTED_PREAMBLE}\n\n"
        f"Research material collected so far:\n{bundle_snapshot[:12000]}"
    )
    retry_msg = (
        "Return ONLY a valid JSON object. Start with '{' end with '}'.\n\n" + user_msg
    )
    u = _run_usage.get()
    try:
        result = parse_json_with_retry(
            nano.synthesize(_GAP_SYSTEM_PROMPT, user_msg, usage=u, role="planning"),
            retry_fn=lambda: nano.synthesize(_GAP_SYSTEM_PROMPT, retry_msg, usage=u, role="planning"),
            context="gap_detection",
        )
    except ParseError:
        msg = f"Gap detection iteration {iteration}: JSON parse failed; continuing with no follow-up queries"
        logger.warning("executor: %s", msg)
        bundle["warnings"].append(msg)
        return {"gaps_found": [], "follow_up_queries": [], "satisfied": False}

    # Validate required keys, default safely if missing
    if "satisfied" not in result:
        logger.warning("executor: gap analysis missing 'satisfied' key, defaulting to False")
        result["satisfied"] = False
    if "gaps_found" not in result:
        result["gaps_found"] = []
    if "follow_up_queries" not in result:
        result["follow_up_queries"] = []
    return result


def _bundle_snapshot(bundle: RawBundle) -> str:
    """Build a compact evidence-only text view of the bundle for gap detection."""
    parts: list[str] = []

    for r in bundle["web_results"][:10]:
        parts.append(
            f"[{r['score']:.2f}] {sanitize_title(r['title'])}\n"
            + wrap_untrusted(r["content"][:300], source=r.get("url", ""))
        )

    for d in bundle["deep_reads"][:5]:
        parts.append(
            f"=== Deep Read: {sanitize_title(d['title'])} ===\n"
            + wrap_untrusted(d["markdown"][:800], source=d.get("url", ""))
        )

    for v in bundle["video_summaries"]:
        video_text = f"TL;DR: {v['tldr']}\nTakeaways: {'; '.join(v.get('takeaways', []))}"
        parts.append(f"=== Video: {sanitize_title(v['title'])} ===\n" + wrap_untrusted(video_text))

    return "\n\n".join(parts)


# ── track runners ─────────────────────────────────────────────────────────────

async def _run_web_track(queries: list[str], bundle: RawBundle) -> None:
    """Track 1: parallel Tavily searches → deep-read top results + high-scoring results."""
    logger.info("executor: web track — %d queries", len(queries))
    all_results = await web_search_many(queries, max_results=5)

    # Collect all unique new results (Reliability #5 — sort by score before any slicing)
    seen_urls: set[str] = set(bundle["sources"])
    new_results: list[dict] = []
    for batch in all_results:
        for r in batch:
            bundle["web_results"].append(r)
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                new_results.append(r)

    if not new_results:
        return

    # Sort by score descending so caps always take the best results (Reliability #5)
    new_results.sort(key=lambda r: r["score"], reverse=True)

    # Reliability #4 — always deep-read top 3 regardless of score,
    # plus any additional results above the threshold (never return 0 deep reads)
    guaranteed = new_results[:3]
    above_threshold = [r for r in new_results[3:] if r["score"] >= _HIGH_SCORE_THRESHOLD]
    to_deep_read = (guaranteed + above_threshold)[:6]  # cap at 6 total

    for r in to_deep_read:
        bundle["sources"].append(r["url"])

    urls_to_read = [r["url"] for r in to_deep_read]
    logger.info(
        "executor: deep-reading %d URLs (top 3 guaranteed + %d above %.2f threshold)",
        len(urls_to_read),
        len(above_threshold[:3]),
        _HIGH_SCORE_THRESHOLD,
    )
    try:
        deep_results = await deep_read_many(urls_to_read)
        bundle["deep_reads"].extend(deep_results)
        failed_reads = len(urls_to_read) - len(deep_results)
        if failed_reads:
            logger.warning(
                "executor: %d of %d deep reads failed (skipped)",
                failed_reads,
                len(urls_to_read),
            )
            bundle["warnings"].append(
                f"{failed_reads} of {len(urls_to_read)} deep read(s) failed and were skipped"
            )
    except Exception as exc:
        # Full detail to the server log; generic message back to the caller.
        logger.error("executor: deep-read failed for %d URLs: %s", len(urls_to_read), exc)
        bundle["warnings"].append(f"Deep-read failed for {len(urls_to_read)} URLs")


async def _run_video_track(plan: ResearchPlan, bundle: RawBundle) -> None:
    """Track 2: YouTube search + summarize across all video_queries in parallel."""
    if not plan.get("video_needed") or not plan.get("video_queries"):
        return
    queries = plan["video_queries"]
    logger.info("executor: video track — %d queries", len(queries))

    async def _safe_search(q: str) -> list[dict]:
        try:
            return await video_search(q, max_results=3)
        except Exception as exc:
            logger.warning("executor: video search failed for %r: %s", q, exc)
            bundle["warnings"].append(f"Video search failed for query: {q}")
            return []

    results_per_query = await asyncio.gather(*[_safe_search(q) for q in queries])

    # Flatten and deduplicate by video_id, preserving relevance order
    seen: set[str] = set()
    all_results: list[dict] = []
    for results in results_per_query:
        for v in results:
            vid_id = v.get("video_id") or v["url"]
            if vid_id not in seen:
                seen.add(vid_id)
                all_results.append(v)

    if not all_results:
        return

    top_videos = all_results[:2]

    async def _safe_summarise(v: dict) -> dict | None:
        try:
            return await video_summarize(v["url"], extract_frames=True)
        except Exception as exc:
            logger.warning("executor: video summarise failed for %s: %s", v["url"], exc)
            bundle["warnings"].append(f"Video summarise failed for {v['url']}")
            return None

    summaries = await asyncio.gather(*[_safe_summarise(v) for v in top_videos])
    for v, s in zip(top_videos, summaries):
        if s:
            bundle["video_summaries"].append(s)
            bundle["sources"].append(v["url"])


# ── public entry points ───────────────────────────────────────────────────────

async def run_async(
    prompt: str,
    depth: str = "deep",
    usage: RunUsage | None = None,
    ctx: Any = None,
) -> RawBundle:
    """
    Async entry point — use this from FastMCP or any async context.

    Args:
        prompt: The research topic / question.
        depth:  "quick" | "deep" | "exhaustive"
        usage:  Optional RunUsage accumulator — tracks tokens across all provider calls.
        ctx:    Optional FastMCP Context — enables progress notifications to the client.
    """
    token_u = _run_usage.set(usage)
    token_c = _run_ctx.set(ctx)
    try:
        return await _run_async(prompt, depth)
    finally:
        _run_usage.reset(token_u)
        _run_ctx.reset(token_c)


def run(prompt: str, depth: str = "deep") -> RawBundle:
    """
    Sync entry point for scripts.

    Safe to call from both sync and async contexts:
    - If no event loop is running, uses asyncio.run().
    - If a loop is already running (e.g. inside FastMCP), applies nest_asyncio
      so asyncio.run() can nest safely.
    """
    try:
        asyncio.get_running_loop()
        # Bug #3 — a loop is already running; patch asyncio to allow nesting
        import nest_asyncio
        nest_asyncio.apply()
    except RuntimeError:
        pass  # no running loop — asyncio.run() is safe as-is

    return asyncio.run(_run_async(prompt, depth))


async def _run_async(prompt: str, depth: str) -> RawBundle:
    from agent.planner import create_plan
    from memory.preferences import get_preferences
    from memory.store import ResearchMemory

    max_iterations = _DEPTH_LIMITS.get(depth, 3)
    prefs = get_preferences()

    # Pull relevant past research from memory
    memory = ResearchMemory()
    past_context = memory.search(prompt, n=3)
    logger.info("executor: found %d past context docs", len(past_context))

    # Generate research plan
    plan = await asyncio.to_thread(create_plan, prompt, past_context=past_context, prefs=prefs)
    logger.info("executor: plan ready — %d initial queries", len(plan["initial_queries"]))

    mcp_ctx = _run_ctx.get()
    if mcp_ctx:
        doc_hint = f" ({plan['doc_type']} doc)" if plan.get("doc_type") else ""
        await mcp_ctx.info(
            f"Plan ready{doc_hint} — {len(plan['initial_queries'])} queries, "
            f"video={'yes' if plan.get('video_needed') else 'no'}"
        )

    bundle: RawBundle = {
        "web_results": [],
        "deep_reads": [],
        "model_knowledge": "",
        "video_summaries": [],
        "sources": [],
        "loops_run": 0,
        "inferred_doc_type": plan.get("doc_type", ""),
        "warnings": [],
        "unresolved_gaps": [],
    }

    queries = plan["initial_queries"]

    for iteration in range(1, max_iterations + 1):
        logger.info("executor: iteration %d/%d", iteration, max_iterations)
        if mcp_ctx:
            await mcp_ctx.info(f"Searching the web (iteration {iteration}/{max_iterations})...")
            await mcp_ctx.report_progress(iteration - 1, max_iterations)

        # Run external-evidence tracks in parallel — return_exceptions so one failing track
        # does not abort the others; each track mutates bundle directly. Video runs once.
        track_coros = [_run_web_track(queries, bundle)]
        track_names = ["web"]
        if iteration == 1:
            track_coros.append(_run_video_track(plan, bundle))
            track_names.append("video")

        track_results = await asyncio.gather(*track_coros, return_exceptions=True)
        for name, res in zip(track_names, track_results):
            if isinstance(res, Exception):
                logger.error("executor: %s track raised an unhandled exception: %s", name, res)
                bundle["warnings"].append(f"{name.capitalize()} track failed (see server logs)")

        logger.info(
            "executor: after iteration %d — %d web results, %d deep reads, %d videos",
            iteration,
            len(bundle["web_results"]),
            len(bundle["deep_reads"]),
            len(bundle["video_summaries"]),
        )

        # Gap detection — always runs even in quick mode
        snapshot = _bundle_snapshot(bundle)
        gap = await asyncio.to_thread(_detect_gaps, snapshot, iteration, max_iterations, bundle)

        logger.info(
            "executor: gap analysis — satisfied=%s, gaps=%d, follow_ups=%d",
            gap.get("satisfied"),
            len(gap.get("gaps_found", [])),
            len(gap.get("follow_up_queries", [])),
        )
        if mcp_ctx:
            if gap.get("satisfied"):
                await mcp_ctx.info("No gaps detected — research complete.")
            else:
                n_gaps = len(gap.get("gaps_found", []))
                await mcp_ctx.info(f"{n_gaps} gap(s) found — running follow-up queries...")

        bundle["loops_run"] = iteration
        if gap.get("satisfied") or iteration == max_iterations:
            if not gap.get("satisfied") and gap.get("gaps_found"):
                bundle["unresolved_gaps"].extend(str(g) for g in gap["gaps_found"] if g)
                bundle["warnings"].append(
                    f"Research stopped with {len(gap['gaps_found'])} unresolved evidence gap(s)"
                )
            break

        # Set up follow-up queries for next iteration
        queries = gap.get("follow_up_queries", [])
        if not queries:
            logger.info("executor: no follow-up queries generated, stopping early")
            break

    # Deduplicate sources
    bundle["sources"] = list(dict.fromkeys(
        safe_source_url(source) for source in bundle["sources"] if source
    ))

    logger.info(
        "executor: done — %d web results, %d deep reads, %d videos, %d sources",
        len(bundle["web_results"]),
        len(bundle["deep_reads"]),
        len(bundle["video_summaries"]),
        len(bundle["sources"]),
    )
    return bundle
