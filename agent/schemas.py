"""Typed contracts for all inter-module data structures.

All types are TypedDicts so they remain plain dicts at runtime — no behavior
change, just accurate type annotations for IDEs and static analysis tools.
"""

from typing import TypedDict

# ── planner output ────────────────────────────────────────────────────────────

class ResearchPlan(TypedDict):
    initial_queries: list[str]
    doc_type: str
    video_needed: bool
    video_queries: list[str]
    model_knowledge_topics: list[str]
    focus_areas: list[str]


# ── executor gap analysis ─────────────────────────────────────────────────────

class GapAnalysis(TypedDict):
    gaps_found: list[str]
    follow_up_queries: list[str]
    satisfied: bool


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


# ── video summarizer output ───────────────────────────────────────────────────

class KeyMoment(TypedDict):
    timestamp: str
    title: str
    summary: str
    screenshot_path: str
    annotation: str


class VideoSummary(TypedDict):
    title: str
    duration: str
    tldr: str
    key_moments: list[KeyMoment]
    takeaways: list[str]
    relevant_to_build: str | None


# ── executor bundle (returned to synthesizer) ─────────────────────────────────

class RawBundle(TypedDict):
    web_results: list[SearchResult]
    deep_reads: list[DeepReadResult]
    model_knowledge: str
    video_summaries: list[VideoSummary]
    sources: list[str]
    loops_run: int
    inferred_doc_type: str
    warnings: list[str]


# ── synthesizer output ────────────────────────────────────────────────────────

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
    model_knowledge: str
    visual_insights: list[VisualInsight]
    diagram_needed: bool
    diagram_type: str | None
    diagram_path: str | None
    sources: list[str]
    citations: list[Citation]


# ── write_document result ─────────────────────────────────────────────────────

class WriteResult(TypedDict):
    """Returned by write_document_async so callers get typed access."""
    path: str
    warnings: list[str]
