"""Typed contracts for all inter-module data structures.

All types are TypedDicts so they remain plain dicts at runtime — no behavior
change, just accurate type annotations for IDEs and static analysis tools.
"""

from typing import TypedDict

# ── web / deep-read / video-search result shapes ──────────────────────────────

class SearchResult(TypedDict):
    """One result from a Tavily web search."""
    url: str
    title: str
    content: str
    score: float


class DeepReadResult(TypedDict):
    """Full-page scrape result from Firecrawl."""
    url: str
    markdown: str
    title: str
    description: str


class VideoResult(TypedDict):
    """One result from a YouTube Data API search."""
    video_id: str
    url: str
    title: str
    description: str
    channel: str
    published_at: str


# ── video transcript output ───────────────────────────────────────────────────

class KeyMoment(TypedDict):
    """An evenly-spaced transcript excerpt, with a frame if one was extracted."""
    timestamp: str
    text: str
    screenshot_path: str


class VideoTranscript(TypedDict):
    title: str
    url: str
    duration: str
    transcript: str
    key_moments: list[KeyMoment]


# ── research output (stored in memory) ────────────────────────────────────────

class Citation(TypedDict):
    """A specific, verifiable claim mapped to the source that supports it."""
    claim: str
    source_url: str
    source_title: str


class ExistingSolution(TypedDict):
    name: str
    what_it_does: str
    gaps: str


class VisualInsight(TypedDict):
    timestamp: str
    annotation: str
    screenshot_path: str


class ResearchOutput(TypedDict):
    summary: str
    problem_statement: str
    target_users: list[str]
    existing_solutions: list[ExistingSolution]
    technical_approach: str
    key_components: list[str]
    external_dependencies: list[str]
    open_questions: list[str]
    # Backward-compatible field; evidence-first synthesis keeps this empty.
    model_knowledge: str
    visual_insights: list[VisualInsight]
    diagram_needed: bool
    diagram_type: str | None
    diagram_path: str | None
    sources: list[str]
    citations: list[Citation]


# ── write_document input / result ─────────────────────────────────────────────

class Section(TypedDict):
    """One report section, written by the host agent."""
    name: str
    content: str


class WriteResult(TypedDict):
    """Returned by write_document_async so callers get typed access."""
    path: str
    warnings: list[str]
