"""FastMCP server — exposes research_and_write() and get_research_history() as MCP tools."""

import asyncio
import logging
import os
from typing import Any

from fastmcp import Context, FastMCP

import config
from agent import executor
from agent.schemas import RunUsage
from agent.synthesizer import synthesize
from memory.store import ResearchMemory
from tools.write_document import write_document_async

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

mcp = FastMCP("resnyn")

_VALID_DEPTHS = {"quick", "deep", "exhaustive"}
_VALID_FORMATS = {"md", "docx", "pdf"}
_VALID_DESTINATIONS = {"file", "notion"}
_VALID_DOC_TYPES = {
    "research", "prd", "architecture", "security", "frontend_spec", "feature_ticket",
}


@mcp.tool()
async def research_and_write(
    prompt: str,
    ctx: Context,
    depth: str = config.DEFAULT_DEPTH,
    doc_type: str | None = None,
    output_format: str = config.DEFAULT_OUTPUT_FORMAT,
    output_destination: str = config.DEFAULT_OUTPUT_DESTINATION,
    notion_parent_id: str | None = None,
) -> dict[str, Any]:
    """
    Research a topic and produce a structured document.

    Runs the full pipeline autonomously:
    memory search → query planning → iterative web/knowledge/video research →
    synthesis → diagram generation → document writing.

    Args:
        prompt: The research topic or question.
        depth: Research depth — "quick" (1 loop, ~$0.08), "deep" (3 loops, ~$0.15),
               or "exhaustive" (5 loops, ~$0.25). Defaults to config DEFAULT_DEPTH.
        doc_type: Output template — "research" | "prd" | "architecture" | "security" |
                  "frontend_spec" | "feature_ticket". Inferred from topic if omitted.
        output_format: "md" | "docx" | "pdf". Defaults to config DEFAULT_OUTPUT_FORMAT.
        output_destination: "file" | "notion". Defaults to config DEFAULT_OUTPUT_DESTINATION.
        notion_parent_id: Notion parent page ID. Required only when output_destination="notion".

    Returns:
        {
            "output_path": str,     # absolute file path, or Notion page URL
            "summary": str,         # 2-3 sentence TL;DR of the research
            "sources_count": int,   # number of sources consulted
            "diagram_path": str,    # absolute PNG path, or "" if no diagram generated
        }
    """
    # Validate all enum-style parameters up front so callers get a clear error immediately.
    if depth not in _VALID_DEPTHS:
        raise ValueError(
            f"Invalid depth {depth!r}. Must be one of: {', '.join(sorted(_VALID_DEPTHS))}"
        )
    if output_format not in _VALID_FORMATS:
        raise ValueError(
            f"Invalid output_format {output_format!r}. Must be one of: {', '.join(sorted(_VALID_FORMATS))}"
        )
    if output_destination not in _VALID_DESTINATIONS:
        raise ValueError(
            f"Invalid output_destination {output_destination!r}. Must be one of: {', '.join(sorted(_VALID_DESTINATIONS))}"
        )
    if doc_type is not None and doc_type not in _VALID_DOC_TYPES:
        raise ValueError(
            f"Invalid doc_type {doc_type!r}. Must be one of: {', '.join(sorted(_VALID_DOC_TYPES))}"
        )

    # Keep the prompt body out of INFO logs (it may contain sensitive research topics);
    # log only non-sensitive parameters at INFO and the prompt itself at DEBUG.
    logger.info("research_and_write: depth=%s doc_type=%s format=%s", depth, doc_type, output_format)
    logger.debug("research_and_write: prompt=%r", prompt[:200])

    # 1. Research loop — executor handles: memory search, planner, iterative web/knowledge/video
    await ctx.info("Planning research queries...")
    run_usage = RunUsage()
    bundle = await executor.run_async(prompt, depth, usage=run_usage, ctx=ctx)
    logger.info(
        "research_and_write: bundle collected — web=%d deep=%d sources=%d",
        len(bundle.get("web_results", [])),
        len(bundle.get("deep_reads", [])),
        len(bundle.get("sources", [])),
    )

    # 2. Synthesize raw bundle → ResearchOutput (sync LLM call → run in thread)
    #    synthesize() auto-saves the output to ChromaDB memory before returning
    await ctx.info(
        f"Research complete — {len(bundle.get('sources', []))} sources, "
        f"{bundle.get('loops_run', 0)} loop(s). Synthesising..."
    )
    output = await asyncio.to_thread(synthesize, bundle, prompt)
    logger.info(
        "research_and_write: synthesized — diagram_needed=%s doc_type_inferred=%s",
        output.get("diagram_needed"),
        output.get("doc_type", "n/a"),
    )

    # 3. Generate diagram + write document (fully async)
    # Resolve doc_type: caller's explicit choice > planner's inference > config default
    resolved_doc_type = doc_type or bundle.get("inferred_doc_type") or config.DEFAULT_DOC_TYPE
    await ctx.info(f"Writing {resolved_doc_type} document ({output_format})...")
    path, doc_warnings = await write_document_async(
        output,
        topic=prompt,
        doc_type=resolved_doc_type,
        output_format=output_format,
        output_destination=output_destination,
        notion_parent_id=notion_parent_id,
    )
    logger.info("research_and_write: document written to %s", path)
    await ctx.info(f"Done — {path}")
    all_warnings = bundle.get("warnings", []) + doc_warnings
    if all_warnings:
        logger.warning("research_and_write: %d warning(s): %s", len(all_warnings), all_warnings)

    return {
        "output_path": path,
        "summary": output.get("summary", ""),
        "sources_count": len(output.get("sources", [])),
        "diagram_path": output.get("diagram_path") or "",
        "loops_run": bundle.get("loops_run", 0),
        "doc_type_used": resolved_doc_type,
        "usage": run_usage.to_dict(),
        "warnings": all_warnings,
    }


@mcp.tool()
def doctor() -> dict[str, Any]:
    """
    Validate the current configuration and report what is working.

    Checks provider credentials, search API keys, memory, and output directory.
    Returns a per-check status and a top-level 'ready' flag. Run this before your
    first research run to confirm everything is wired up correctly.

    Returns:
        {
            "provider": str,            # MODEL_PROVIDER value
            "planning_model": str,      # model/deployment used for planning
            "writing_model": str,       # model/deployment used for writing
            "vision_model": str,        # model/deployment used for vision (if set)
            "checks": {
                "planning_provider": "ok" | "error: <reason>",
                "writing_provider":  "ok" | "error: <reason>",
                "vision_provider":   "ok" | "skipped — VISION_PROVIDER not set" | "error: <reason>",
                "tavily":            "ok" | "skipped — TAVILY_API_KEY not set",
                "firecrawl":         "ok" | "skipped — FIRECRAWL_API_KEY not set",
                "youtube":           "ok" | "skipped — YOUTUBE_API_KEY not set",
                "memory":            "ok — N past runs found" | "error: <reason>",
                "output_dir":        "ok — <path>" | "error: <reason>",
            },
            "ready": bool,              # True only if all non-skipped checks pass
        }
    """
    checks: dict[str, str] = {}
    planning_model = ""
    writing_model = ""
    vision_model = ""

    # ── Planning provider ────────────────────────────────────────────────────
    try:
        p = config.get_nano_provider()
        planning_model = getattr(p, "deployment", None) or getattr(p, "model", "")
        checks["planning_provider"] = "ok"
    except Exception as exc:
        checks["planning_provider"] = f"error: {exc}"

    # ── Writing provider ─────────────────────────────────────────────────────
    try:
        s = config.get_smart_provider()
        writing_model = getattr(s, "deployment", None) or getattr(s, "model", "")
        checks["writing_provider"] = "ok"
    except Exception as exc:
        checks["writing_provider"] = f"error: {exc}"

    # ── Vision provider (optional) ───────────────────────────────────────────
    if config.VISION_PROVIDER:
        try:
            v = config.get_vision_provider()
            vision_model = getattr(v, "deployment", None) or getattr(v, "model", "")
            checks["vision_provider"] = "ok"
        except Exception as exc:
            checks["vision_provider"] = f"error: {exc}"
    else:
        checks["vision_provider"] = "skipped — VISION_PROVIDER not set"

    # ── Search APIs ──────────────────────────────────────────────────────────
    checks["tavily"] = (
        "ok" if config.TAVILY_API_KEY else "skipped — TAVILY_API_KEY not set"
    )
    checks["firecrawl"] = (
        "ok" if config.FIRECRAWL_API_KEY else "skipped — FIRECRAWL_API_KEY not set"
    )
    checks["youtube"] = (
        "ok" if config.YOUTUBE_API_KEY else "skipped — YOUTUBE_API_KEY not set (video track disabled)"
    )

    # ── Memory ───────────────────────────────────────────────────────────────
    try:
        mem = ResearchMemory()
        count = mem._collection.count()
        checks["memory"] = f"ok — {count} past run{'s' if count != 1 else ''} found"
    except Exception as exc:
        checks["memory"] = f"error: {exc}"

    # ── Output directory ─────────────────────────────────────────────────────
    out_dir = os.path.abspath(config.DEFAULT_OUTPUT_DIR)
    try:
        os.makedirs(out_dir, exist_ok=True)
        checks["output_dir"] = f"ok — {out_dir}"
    except Exception as exc:
        checks["output_dir"] = f"error: {exc}"

    ready = all(
        v == "ok" or v.startswith("ok —") or v.startswith("skipped")
        for v in checks.values()
    )

    return {
        "provider": config.MODEL_PROVIDER,
        "planning_model": planning_model,
        "writing_model": writing_model,
        "vision_model": vision_model,
        "checks": checks,
        "ready": ready,
    }


@mcp.tool()
def preview_research_plan(
    prompt: str,
    doc_type: str | None = None,
) -> dict[str, Any]:
    """
    Generate a research plan without running any research.

    Runs only the planner (one cheap model call). Returns the queries it would
    run, the inferred document type, and estimated costs per depth level. Use
    this to preview what will happen before committing to a full research run.

    Args:
        prompt:   The research topic or question.
        doc_type: Optional override for the document type. If omitted, the
                  planner infers it from the prompt.

    Returns:
        {
            "doc_type": str,                  # inferred or overridden
            "initial_queries": list[str],     # web search queries
            "video_needed": bool,
            "video_queries": list[str],
            "focus_areas": list[str],
            "estimated_cost": {
                "quick":      "~$0.08  (1 loop)",
                "deep":       "~$0.15  (3 loops)",
                "exhaustive": "~$0.25  (5 loops)",
            },
        }
    """
    from agent.planner import create_plan
    from memory.preferences import get_preferences
    from memory.store import ResearchMemory

    prefs = get_preferences()
    if doc_type:
        prefs = prefs._replace(doc_type=doc_type)

    mem = ResearchMemory()
    past = mem.search(prompt, n=2)

    plan = create_plan(prompt, past_context=past, prefs=prefs)

    return {
        "doc_type": plan["doc_type"],
        "initial_queries": plan["initial_queries"],
        "video_needed": plan["video_needed"],
        "video_queries": plan["video_queries"],
        "focus_areas": plan["focus_areas"],
        "estimated_cost": {
            "quick":      "~$0.08  (1 loop)",
            "deep":       "~$0.15  (3 loops)",
            "exhaustive": "~$0.25  (5 loops)",
        },
    }


@mcp.tool()
def get_research_history(n: int = 10) -> list[dict[str, Any]]:
    """
    Return the n most recent past research topics from memory.

    Useful for reviewing what has already been researched before starting a new run,
    or for finding a prior result to build on.

    Args:
        n: How many entries to return (default 10, max meaningful value ~100).

    Returns:
        List of {"topic": str, "timestamp": str, "summary": str} dicts, newest first.
        Returns an empty list if memory is empty.
    """
    memory = ResearchMemory()
    return memory.list_recent(n)


if __name__ == "__main__":
    mcp.run()
