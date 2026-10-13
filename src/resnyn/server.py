"""FastMCP server — exposes doctor() and get_research_history() as MCP tools.

resnyn makes no model calls: the host agent (Claude Code, Codex, ...) does all the
reasoning. Research tools arrive in later phases; see ROADMAP.md.
"""

import importlib.util
import logging
import os
from typing import Any

from fastmcp import FastMCP

from resnyn import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

mcp = FastMCP("resnyn")

# Optional extras and the top-level modules that prove each one is installed.
_EXTRAS: dict[str, tuple[str, ...]] = {
    "search": ("tavily", "firecrawl"),
    "video": ("googleapiclient", "youtube_transcript_api", "yt_dlp"),
    "docx": ("docx",),
    "notion": ("notion_client",),
    "diagrams": ("diagrams", "graphviz"),
    "memory": ("chromadb",),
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
def doctor() -> dict[str, Any]:
    """
    Validate the current configuration and report what is working.

    Checks optional search API keys, memory, the output directory, and which optional
    extras are installed. resnyn makes no model calls, so there are no model checks.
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
            },
            "extras": {"search": bool, "video": bool, "docx": bool,
                       "notion": bool, "diagrams": bool, "memory": bool},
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
def get_research_history(n: int = 10) -> list[dict[str, Any]]:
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


def main() -> None:
    """Run the resnyn MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
