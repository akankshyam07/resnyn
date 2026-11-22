"""Loads .env and exposes configuration. resnyn makes no model calls, so there are no model keys."""

import os

from dotenv import load_dotenv

load_dotenv()


def _optional(key: str, default: str = "") -> str:
    """Get an env var, stripped, or default if unset."""
    return os.getenv(key, default).strip()


# ── Search ────────────────────────────────────────────────────────────────────
# Validated lazily inside each tool so get_research_history() never fails at startup.
TAVILY_API_KEY: str = _optional("TAVILY_API_KEY")
FIRECRAWL_API_KEY: str = _optional("FIRECRAWL_API_KEY")
YOUTUBE_API_KEY: str = _optional("YOUTUBE_API_KEY")

# ── Runs ──────────────────────────────────────────────────────────────────────
# Every research run gets a directory here: manifest, trace, evidence ledger, report.
RUNS_DIR: str = _optional("RESNYN_RUNS_DIR", "~/.resnyn/runs")
# A label only: the model `resnyn bench --model` asked the host agent to use, stored in each
# run's manifest so runs can be compared by host. resnyn never calls it.
HOST_MODEL: str = _optional("RESNYN_HOST_MODEL")

# ── Fetch cache ───────────────────────────────────────────────────────────────
# fetch keeps every response body here. Online, a cached page is reused until it is
# CACHE_MAX_AGE_HOURS old; with RESNYN_OFFLINE set, nothing touches the network and
# fetch serves cached pages of any age (replaying a run, frozen eval corpora).
CACHE_DIR: str = _optional("RESNYN_CACHE_DIR", "~/.resnyn/cache")
CACHE_MAX_AGE_HOURS: float = float(_optional("RESNYN_CACHE_MAX_AGE_HOURS", "24"))
OFFLINE: bool = _optional("RESNYN_OFFLINE").lower() in {"1", "true", "yes", "on"}

# ── Output ────────────────────────────────────────────────────────────────────
# Only `resnyn render --format notion` uses these: an integration token, and the page
# (id or URL) new report pages are created under.
NOTION_API_KEY: str = _optional("NOTION_API_KEY")
NOTION_PARENT_ID: str = _optional("NOTION_PARENT_ID")
DEFAULT_OUTPUT_DIR: str = _optional("DEFAULT_OUTPUT_DIR", "./outputs")

# ── Memory / Output defaults ──────────────────────────────────────────────────
MEMORY_DIR: str = _optional("MEMORY_DIR", "./memory/db")
DEFAULT_OUTPUT_FORMAT: str = _optional("DEFAULT_OUTPUT_FORMAT", "docx")
DEFAULT_DOC_TYPE: str = _optional("DEFAULT_DOC_TYPE", "research")
DEFAULT_OUTPUT_DESTINATION: str = _optional("DEFAULT_OUTPUT_DESTINATION", "file")
