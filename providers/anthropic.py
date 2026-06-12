"""Anthropic provider — Claude models via the anthropic SDK."""

import logging

import anthropic as _anthropic

import config
from providers.base import ModelProvider
from providers.errors import ErrorCategory, ProviderError

logger = logging.getLogger(__name__)


def _normalize(exc: Exception, model: str) -> ProviderError:
    """Map an anthropic SDK exception to a typed ProviderError."""
    if isinstance(exc, _anthropic.AuthenticationError):
        category = ErrorCategory.AUTH
    elif isinstance(exc, _anthropic.RateLimitError):
        category = ErrorCategory.RATE_LIMIT
    elif isinstance(exc, _anthropic.APITimeoutError):
        category = ErrorCategory.TIMEOUT
    elif isinstance(exc, _anthropic.BadRequestError):
        msg = str(exc).lower()
        category = (
            ErrorCategory.CONTEXT_LENGTH
            if any(k in msg for k in ("context", "token", "length", "maximum"))
            else ErrorCategory.BAD_REQUEST
        )
    elif isinstance(exc, _anthropic.InternalServerError):
        category = ErrorCategory.UNAVAILABLE
    elif isinstance(exc, _anthropic.APIConnectionError):
        category = ErrorCategory.TIMEOUT
    else:
        category = ErrorCategory.UNKNOWN
    return ProviderError(f"Anthropic({model}): {exc}", category, original=exc)


class AnthropicProvider(ModelProvider):
    """ModelProvider backed by the Anthropic API.

    supports_vision=True reflects the model's capability. However, config.get_vision_provider()
    currently only routes to AzureProvider — Anthropic cannot be selected as the vision provider
    via VISION_PROVIDER env var yet. synthesize_vision() is implemented for future use.
    """

    supports_vision: bool = True

    def __init__(self, model: str) -> None:
        self.model = model
        self._client = _anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    def synthesize(self, system: str, user: str) -> str:
        """Send a system + user message pair and return the model response."""
        from providers._retry import call_with_retry

        def _call() -> str:
            try:
                response = self._client.messages.create(
                    model=self.model,
                    max_tokens=8192,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                )
                return response.content[0].text
            except ProviderError:
                raise
            except Exception as exc:
                logger.error("AnthropicProvider.synthesize error (model=%s): %s", self.model, exc)
                raise _normalize(exc, self.model) from exc

        return call_with_retry(_call, context=f"model={self.model}")

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
    ) -> str:
        """Send a message with an inline image using the Anthropic vision format."""
        from providers._retry import call_with_retry

        def _call() -> str:
            try:
                response = self._client.messages.create(
                    model=self.model,
                    max_tokens=1024,
                    system=system,
                    messages=[{"role": "user", "content": [
                        {"type": "image", "source": {
                            "type": "base64",
                            "media_type": mime_type,
                            "data": image_b64,
                        }},
                        {"type": "text", "text": user},
                    ]}],
                )
                return response.content[0].text
            except ProviderError:
                raise
            except Exception as exc:
                logger.error("AnthropicProvider.synthesize_vision error (model=%s): %s", self.model, exc)
                raise _normalize(exc, self.model) from exc

        return call_with_retry(_call, context=f"model={self.model}")
