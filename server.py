"""FastMCP server — exposes doctor() and get_research_history() as MCP tools.

resnyn makes no model calls: the host agent (Claude Code, Codex, ...) does all the
reasoning. Research tools arrive in later phases; see ROADMAP.md.
"""

import logging
import os
from typing import Any

from fastmcp import FastMCP

import config
from memory.store import ResearchMemory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

mcp = FastMCP("resnyn")


@mcp.tool()
def doctor() -> dict[str, Any]:
    """
    Validate the current configuration and report what is working.

    Checks optional search API keys, memory, and the output directory. resnyn makes no
    model calls, so there are no model checks. Returns a per-check status and a
    top-level 'ready' flag.

    Returns:
        {
            "checks": {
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

    return {"checks": checks, "ready": ready}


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
