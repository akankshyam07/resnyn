"""Abstract base class that every model provider must implement."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agent.schemas import RunUsage


class ModelProvider(ABC):
    """Single interface all providers must satisfy."""

    supports_vision: bool = False

    @abstractmethod
    def synthesize(
        self,
        system: str,
        user: str,
        *,
        usage: RunUsage | None = None,
        role: str = "writing",
    ) -> str:
        """Send a system + user message pair and return the response as a plain string.

        Args:
            system: System prompt.
            user:   User message.
            usage:  Optional RunUsage accumulator — when provided the provider
                    records prompt/completion token counts after every call.
            role:   Which role this call belongs to ('planning' | 'writing' | 'vision').
                    Used to bucket tokens in the accumulator.
        """
        raise NotImplementedError

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
        *,
        usage: RunUsage | None = None,
    ) -> str:
        """Send a message with an inline image. Falls back to text-only for providers without vision."""
        return self.synthesize(system, user, usage=usage, role="vision")
