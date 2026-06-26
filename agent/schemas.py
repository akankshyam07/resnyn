"""Typed contracts for all inter-module data structures.

All types are TypedDicts so they remain plain dicts at runtime — no behavior
change, just accurate type annotations for IDEs and static analysis tools.
RunUsage is a dataclass (not a TypedDict) because it is a mutable accumulator.
"""

from dataclasses import dataclass, field
from typing import TypedDict

# ── planner output ────────────────────────────────────────────────────────────

class ResearchPlan(TypedDict):
    initial_queries: list[str]
    doc_type: str
    video_needed: bool
    video_queries: list[str]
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
    # Backward-compatible field; evidence-first runs keep this empty.
    model_knowledge: str
    video_summaries: list[VideoSummary]
    sources: list[str]
    loops_run: int
    inferred_doc_type: str
    warnings: list[str]
    unresolved_gaps: list[str]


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
    # Backward-compatible field; evidence-first synthesis keeps this empty.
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


# ── per-run token + cost accumulator ─────────────────────────────────────────

# Approximate cost per 1M tokens (input + output blended) for known models.
# Used only for estimates — always labelled as such in responses.
_COST_PER_1M: dict[str, float] = {
    # OpenAI
    "gpt-4.1-nano":  0.60,
    "gpt-4.1-mini":  1.60,
    "gpt-4.1":      10.00,
    "gpt-4o":        5.00,
    "gpt-4o-mini":   0.30,
    # Anthropic (via OpenRouter / gateway)
    "claude-haiku-4-5":  1.00,
    "claude-sonnet-4-5": 9.00,
    "claude-opus-4":    60.00,
    # Google (via OpenRouter / gateway)
    "gemini-2.5-flash": 0.30,
    "gemini-2.5-pro":   5.00,
    # DeepSeek
    "deepseek-chat": 0.55,
    # Groq / fast inference hosts — same base models, different pricing
    "llama-3.3-70b-versatile": 0.59,
}


@dataclass
class RunUsage:
    """Accumulates token counts across all provider calls in one research run."""

    planning_input_tokens: int = 0
    planning_output_tokens: int = 0
    writing_input_tokens: int = 0
    writing_output_tokens: int = 0
    vision_input_tokens: int = 0
    vision_output_tokens: int = 0

    # Model names recorded on first add — used for cost estimates
    _planning_model: str = field(default="", repr=False)
    _writing_model: str = field(default="", repr=False)

    def add(
        self,
        role: str,
        input_tokens: int,
        output_tokens: int,
        model: str = "",
    ) -> None:
        """Record usage for one provider call. role: 'planning' | 'writing' | 'vision'."""
        if role == "planning":
            self.planning_input_tokens += input_tokens
            self.planning_output_tokens += output_tokens
            if model and not self._planning_model:
                self._planning_model = model
        elif role == "writing":
            self.writing_input_tokens += input_tokens
            self.writing_output_tokens += output_tokens
            if model and not self._writing_model:
                self._writing_model = model
        else:
            self.vision_input_tokens += input_tokens
            self.vision_output_tokens += output_tokens

    @property
    def total_tokens(self) -> int:
        return (
            self.planning_input_tokens + self.planning_output_tokens
            + self.writing_input_tokens + self.writing_output_tokens
            + self.vision_input_tokens + self.vision_output_tokens
        )

    def _estimate_model_cost(self, model: str, input_tok: int, output_tok: int) -> float:
        """Look up blended per-1M rate; fall back to 0 (unknown) so estimate still runs."""
        # Match on substring so "gpt-4.1-nano" matches a deployment named "prod-nano"
        rate = next(
            (v for k, v in _COST_PER_1M.items() if k in model.lower()),
            None,
        )
        if rate is None:
            return 0.0
        return (input_tok + output_tok) / 1_000_000 * rate

    def to_dict(self) -> dict:
        """Serialise to a plain dict suitable for the MCP response."""
        planning_total = self.planning_input_tokens + self.planning_output_tokens
        writing_total = self.writing_input_tokens + self.writing_output_tokens
        vision_total = self.vision_input_tokens + self.vision_output_tokens

        planning_cost = self._estimate_model_cost(
            self._planning_model, self.planning_input_tokens, self.planning_output_tokens
        )
        writing_cost = self._estimate_model_cost(
            self._writing_model, self.writing_input_tokens, self.writing_output_tokens
        )
        known = planning_cost > 0 or writing_cost > 0

        return {
            "planning_tokens": planning_total,
            "writing_tokens": writing_total,
            "vision_tokens": vision_total,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": round(planning_cost + writing_cost, 4) if known else None,
            "cost_note": (
                "estimate only — based on approximate public rates"
                if known
                else "model not in known-rates table; set to null"
            ),
        }
