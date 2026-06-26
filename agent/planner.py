"""Planner — converts a research prompt into a concrete ResearchPlan using GPT-4.1-nano."""

import logging

import config
from agent.json_utils import ParseError, parse_json_with_retry
from agent.schemas import ResearchPlan
from memory.preferences import Preferences

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a senior technical research planner. Your job is to decompose a research prompt into \
a precise, actionable research plan.

Rules:
- Be specific and technical. Never write vague queries like "overview of X" or "what is X".
- Queries must target concrete things: specific APIs, failure modes, pricing details, \
  architecture patterns, known bugs, CVEs, benchmark numbers, migration steps.
- Plan only external evidence collection. Do not ask for model-only knowledge dumps.
- Infer doc_type from the prompt if not stated. Options: research | prd | architecture | \
  security | frontend_spec | feature_ticket.
- Set video_needed=true only if the topic is highly visual or tutorial-heavy.
- Return ONLY valid JSON. No markdown fences. No preamble. Start with '{'.

Output schema (all fields required):
{
  "initial_queries": ["query1", "query2", "query3", "query4"],
  "doc_type": "research",
  "video_needed": false,
  "video_queries": [],
  "focus_areas": ["area1", "area2"]
}
"""


def _build_user_prompt(
    prompt: str,
    past_context: list[dict],
    prefs: Preferences,
) -> str:
    """Assemble the full user message from prompt + memory context + preferences."""
    parts = [f"Research prompt: {prompt}"]

    parts.append(f"Output format: {prefs.output_format}")
    parts.append(f"Doc type preference: {prefs.doc_type} (override if prompt implies otherwise)")
    parts.append(f"Depth: {prefs.depth}")

    if past_context:
        summaries = []
        for past in past_context[:3]:
            s = past.get("summary", "")
            if s:
                summaries.append(f"- {s[:200]}")
        if summaries:
            parts.append(
                "Already known from past research (avoid re-covering this ground):\n"
                + "\n".join(summaries)
            )

    return "\n\n".join(parts)


_VALID_DOC_TYPES = {
    "research", "prd", "architecture", "security", "frontend_spec", "feature_ticket",
}


def _validate_plan(data: dict) -> ResearchPlan:
    """Ensure all required keys are present; coerce or default bad values rather than crashing."""
    required = {"initial_queries", "doc_type", "video_needed", "video_queries", "focus_areas"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"ResearchPlan missing keys: {missing}")

    # initial_queries: must be a list of strings with at least 4 items
    if not isinstance(data["initial_queries"], list) or len(data["initial_queries"]) < 4:
        raise ValueError(
            f"initial_queries must have at least 4 items, got {len(data.get('initial_queries', []))}"
        )
    data["initial_queries"] = [str(q) for q in data["initial_queries"]]

    # doc_type: unknown values fall back to "research" rather than crashing downstream
    if data["doc_type"] not in _VALID_DOC_TYPES:
        logger.warning(
            "planner: unknown doc_type %r, defaulting to 'research'", data["doc_type"]
        )
        data["doc_type"] = "research"

    # video_needed: coerce any truthy/falsy value to a real bool
    data["video_needed"] = bool(data["video_needed"])

    # list-of-string fields: coerce non-lists to [] and stringify items
    for field in ("video_queries", "focus_areas"):
        if not isinstance(data[field], list):
            logger.warning("planner: %r is not a list, resetting to []", field)
            data[field] = []
        else:
            data[field] = [str(item) for item in data[field]]

    return data


def create_plan(
    prompt: str,
    past_context: list[dict] | None = None,
    prefs: Preferences | None = None,
) -> ResearchPlan:
    """
    Generate a ResearchPlan from a research prompt.

    Args:
        prompt:       The raw research question from the user.
        past_context: ResearchOutputs from memory relevant to this prompt.
        prefs:        User defaults; loaded from .env if not supplied.
    """
    if past_context is None:
        past_context = []
    if prefs is None:
        from memory.preferences import get_preferences
        prefs = get_preferences()

    nano = config.get_nano_provider()
    user_msg = _build_user_prompt(prompt, past_context, prefs)

    logger.info("planner.create_plan prompt=%r", prompt[:80])

    from agent.executor import _run_usage
    u = _run_usage.get()

    raw = nano.synthesize(_SYSTEM_PROMPT, user_msg, usage=u, role="planning")
    retry_msg = (
        "Return ONLY a valid JSON object. No prose, no markdown. "
        "Start with '{' and end with '}'.\n\n" + user_msg
    )

    try:
        plan = _validate_plan(
            parse_json_with_retry(
                raw,
                retry_fn=lambda: nano.synthesize(_SYSTEM_PROMPT, retry_msg, usage=u, role="planning"),
                context="planner",
            )
        )
    except ParseError as exc:
        raise ValueError(f"Planner failed to produce a valid plan: {exc}") from exc

    logger.info(
        "planner.create_plan done: %d queries, video_needed=%s, doc_type=%s",
        len(plan["initial_queries"]),
        plan["video_needed"],
        plan["doc_type"],
    )
    return plan
