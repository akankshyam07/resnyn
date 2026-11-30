"""Report profiles: the sections a kind of report is expected to have.

A profile is a short list of headings with one line on what each holds. The host picks
one at start_run and writes those sections (plus any others it needs); finish_run warns
about the ones it left out. resnyn only compares headings, it never judges content.

The legacy set keeps the section lists of the v0.1 product templates (PRD, architecture,
security, frontend spec, feature ticket) for users who still want those document shapes.
Their per-section writing prompts were for the server-side writer and are gone with it.
"""

import re
from typing import Any

_LIMITS = "What the evidence does not settle; cite the partial, contested or single-source claims."

# name -> description, legacy flag, [(heading, purpose)]
PROFILES: dict[str, dict[str, Any]] = {
    "brief": {
        "description": "A direct answer with the evidence behind it.",
        "legacy": False,
        "sections": [
            ("Answer", "The answer to the question in a few sentences, citing claims."),
            ("Evidence", "The supported claims the answer rests on, strongest first."),
            ("Limitations", _LIMITS),
        ],
    },
    "literature_review": {
        "description": "What research on a topic has established, by theme.",
        "legacy": False,
        "sections": [
            ("Established findings", "Results that independent papers agree on."),
            ("Contested findings", "Where papers disagree, with both sides cited."),
            ("Open problems", "What the literature leaves unanswered."),
        ],
    },
    "comparison": {
        "description": "Options weighed against criteria, ending in a recommendation.",
        "legacy": False,
        "sections": [
            ("Options", "What each option is, in a sentence or two each."),
            ("Comparison", "A table of options by criterion whose cells cite claims."),
            ("Recommendation", "The choice that follows from the supported claims only."),
            ("Limitations", _LIMITS),
        ],
    },
    "fact_check": {
        "description": "A verdict per checked statement, with the quotes.",
        "legacy": False,
        "sections": [
            ("Verdicts", "Each statement: confirmed, contradicted or unverified."),
            ("Evidence", "Per statement, the claims for and against it."),
            ("Limitations", _LIMITS),
        ],
    },
    "survey": {
        "description": "A map of a space: what exists, by category.",
        "legacy": False,
        "sections": [
            ("Map of the space", "A table of the items found, by category."),
            ("Gaps", "Categories or items that could not be sourced."),
            ("Where to go deeper", "Which parts would repay a focused run."),
        ],
    },
    "prd": {
        "description": "Product requirements document (v0.1 template).",
        "legacy": True,
        "sections": [(h, "") for h in (
            "Overview", "Problem Statement", "Goals", "Non-Goals", "Target Users", "Use Cases",
            "User Stories", "Functional Requirements", "Non-Functional Requirements",
            "User Experience Requirements", "Data Requirements", "Success Metrics",
            "Dependencies", "Risks and Mitigations", "Rollout Plan")],
    },
    "architecture": {
        "description": "Architecture document (v0.1 template).",
        "legacy": True,
        "sections": [(h, "") for h in (
            "Overview", "Context", "Goals and Constraints", "High-Level Architecture",
            "Component Breakdown", "Data Flow", "API Design", "Data Model", "Infrastructure",
            "Security Architecture", "Scalability and Performance",
            "Reliability and Failure Handling", "Observability", "Alternatives Considered",
            "Migration or Rollout Plan")],
    },
    "security": {
        "description": "Security review (v0.1 template).",
        "legacy": True,
        "sections": [(h, "") for h in (
            "Overview", "Scope", "Assets", "Actors", "Trust Boundaries", "Data Classification",
            "Authentication", "Authorization", "Secrets Management", "Threat Model",
            "Security Controls", "Logging and Auditability", "Abuse Cases",
            "Third-Party and Supply Chain Risk", "Residual Risk", "Security Test Plan")],
    },
    "frontend_spec": {
        "description": "Frontend specification (v0.1 template).",
        "legacy": True,
        "sections": [(h, "") for h in (
            "Overview", "User Goals", "Screens and Routes", "Layout Structure", "Components",
            "User Flows", "Data Requirements", "UI States", "Validation Rules",
            "Interaction Details", "Accessibility Requirements", "Responsive Behavior",
            "Analytics and Events", "Dependencies")],
    },
    "feature_ticket": {
        "description": "Feature ticket (v0.1 template).",
        "legacy": True,
        "sections": [(h, "") for h in (
            "Summary", "Background", "User Story", "Requirements", "Acceptance Criteria",
            "Technical Notes", "UX Notes", "Edge Cases", "Dependencies",
            "Testing Requirements", "Definition of Done")],
    },
}

# playbook -> the profile start_run applies when the host names none ("none" opts out)
DEFAULTS = {"iterative": "brief", "survey": "survey", "fact_check": "fact_check",
            "literature_review": "literature_review", "compare": "comparison"}


def names(legacy: bool) -> list[str]:
    """Profile names of the research set, or of the legacy set."""
    return [name for name, profile in PROFILES.items() if profile["legacy"] == legacy]


def describe(name: str) -> dict[str, Any]:
    """A profile as start_run returns it (results.Profile)."""
    if name not in PROFILES:
        raise ValueError(f"unknown profile {name!r}; choose from {', '.join(names(False))} "
                         f"(legacy: {', '.join(names(True))})")
    profile = PROFILES[name]
    return {"name": name, "description": profile["description"],
            "sections": [{"heading": h, "purpose": p} for h, p in profile["sections"]]}


def profile_text(name: str) -> str:
    """Instructions for writing to a profile, appended to the playbook text."""
    profile = describe(name)
    lines = [f"## Report profile: {name}", "", profile["description"],
             "Pass finish_run sections with these headings, in this order. You may add "
             "sections between them; finish_run warns about any of these that is missing.", ""]
    lines += [f"- {s['heading']}" + (f": {s['purpose']}" if s["purpose"] else "")
              for s in profile["sections"]]
    return "\n".join(lines) + "\n"


def missing_sections(name: str, headings: list[str]) -> list[str]:
    """Profile headings that no report heading contains (case and punctuation folded).

    "Recommendation: pgvector" satisfies "Recommendation". An unknown profile name (a run
    from a newer resnyn) has no expectations.
    """
    written = [f" {_fold(heading)} " for heading in headings]
    return [heading for heading, _ in PROFILES.get(name, {"sections": []})["sections"]
            if not any(f" {_fold(heading)} " in w for w in written)]


def _fold(heading: str) -> str:
    """Lowercase words of a heading, separated by single spaces."""
    return " ".join(re.findall(r"[a-z0-9]+", heading.casefold()))
