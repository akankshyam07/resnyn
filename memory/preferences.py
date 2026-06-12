"""User research preferences loaded from environment variables via config."""

from dataclasses import dataclass

import config


@dataclass(frozen=True)
class Preferences:
    """Immutable snapshot of user defaults for a research run."""

    depth: str               # quick | deep | exhaustive
    output_format: str       # docx | md | pdf
    doc_type: str            # research | prd | architecture | security | frontend_spec | feature_ticket
    output_destination: str  # file | notion


def get_preferences() -> Preferences:
    """Return user preferences as read from .env at startup."""
    return Preferences(
        depth=config.DEFAULT_DEPTH,
        output_format=config.DEFAULT_OUTPUT_FORMAT,
        doc_type=config.DEFAULT_DOC_TYPE,
        output_destination=config.DEFAULT_OUTPUT_DESTINATION,
    )
