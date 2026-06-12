"""Exponential backoff retry for transient provider errors."""

import logging
import time
from collections.abc import Callable
from typing import TypeVar

from providers.errors import ProviderError

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Delays between attempts: 1 s, 4 s — giving 3 total attempts.
# time.sleep is safe here: providers are called either from asyncio.to_thread()
# (knowledge track, synthesizer, write_document) or synchronously on the event
# loop (planner, gap detection). The latter blocks briefly, which is acceptable
# for a single-user tool where transient retries are rare.
_RETRY_DELAYS = (1.0, 4.0)


def call_with_retry(fn: Callable[[], T], context: str = "") -> T:
    """
    Call fn up to 3 times, retrying only on transient ProviderErrors.

    Non-transient errors (auth, bad_request, context_length) are re-raised
    immediately — retrying them will never succeed.
    """
    ctx = f" [{context}]" if context else ""
    for attempt, delay in enumerate(_RETRY_DELAYS, start=1):
        try:
            return fn()
        except ProviderError as exc:
            if not exc.is_transient:
                raise
            logger.warning(
                "provider transient error (attempt %d, retrying in %.0fs)%s: %s",
                attempt, delay, ctx, exc,
            )
            time.sleep(delay)
    # Final attempt — let any exception propagate
    try:
        return fn()
    except ProviderError as exc:
        if exc.is_transient:
            logger.error("provider gave up after %d attempts%s: %s", len(_RETRY_DELAYS) + 1, ctx, exc)
        raise
