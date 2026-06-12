"""Centralized JSON parsing and validation for LLM responses."""

import json
import logging
import re
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


class ParseError(Exception):
    """Raised when an LLM response cannot be parsed as valid JSON after all retries."""


def _strip_fences(raw: str) -> str:
    """Remove markdown code fences that models sometimes add despite instructions."""
    stripped = raw.strip()
    stripped = re.sub(r"^```(?:json)?\s*\n?", "", stripped)
    stripped = re.sub(r"\n?```\s*$", "", stripped)
    return stripped.strip()


def parse_json(raw: str, context: str = "") -> dict[str, Any]:
    """
    Parse an LLM response string into a JSON dict.

    Strips markdown fences before parsing. Raises ParseError on failure — never returns
    None or a partial result, so callers can rely on a clean dict or a clear exception.
    """
    cleaned = _strip_fences(raw)
    try:
        result = json.loads(cleaned)
        if not isinstance(result, dict):
            raise ParseError(
                f"Expected a JSON object, got {type(result).__name__}"
                + (f" [{context}]" if context else "")
            )
        return result
    except json.JSONDecodeError as exc:
        raise ParseError(
            f"Invalid JSON{' [' + context + ']' if context else ''}: {exc}"
        ) from exc


def parse_json_with_retry(
    first_raw: str,
    retry_fn: Callable[[], str],
    context: str = "",
) -> dict[str, Any]:
    """
    Try to parse first_raw; on failure call retry_fn() once and try again.

    retry_fn should call the provider with a stricter "return only JSON" prompt.
    Raises ParseError if both attempts fail.
    """
    try:
        return parse_json(first_raw, context)
    except ParseError as first_exc:
        logger.warning("json_utils: first parse failed (%s), retrying", first_exc)
        try:
            retry_raw = retry_fn()
            return parse_json(retry_raw, context)
        except ParseError as second_exc:
            raise ParseError(
                f"JSON parse failed after retry [{context}]: {second_exc}"
            ) from second_exc
