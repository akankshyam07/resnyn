"""Abstract base class that every model provider must implement."""

from abc import ABC, abstractmethod


class ModelProvider(ABC):
    """Single interface all providers must satisfy."""

    supports_vision: bool = False

    @abstractmethod
    def synthesize(self, system: str, user: str) -> str:
        """Send a system + user message pair and return the response as a plain string."""
        raise NotImplementedError

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
    ) -> str:
        """Send a message with an inline image. Falls back to text-only for providers without vision."""
        return self.synthesize(system, user)
