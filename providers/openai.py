"""OpenAI API provider — GPT-4.1-nano and GPT-4.1-mini via the openai SDK."""

import logging

import openai as _openai

import config
from providers.base import ModelProvider
from providers.errors import ErrorCategory, ProviderError

logger = logging.getLogger(__name__)

_CONTEXT_KEYWORDS = ("context", "token", "length", "maximum")


def _normalize(exc: Exception, model: str) -> ProviderError:
    """Map an openai SDK exception to a typed ProviderError."""
    if isinstance(exc, _openai.AuthenticationError):
        category = ErrorCategory.AUTH
    elif isinstance(exc, _openai.RateLimitError):
        category = ErrorCategory.RATE_LIMIT
    elif isinstance(exc, (_openai.APITimeoutError, _openai.APIConnectionError)):
        category = ErrorCategory.TIMEOUT
    elif isinstance(exc, _openai.BadRequestError):
        msg = str(exc).lower()
        category = (
            ErrorCategory.CONTEXT_LENGTH
            if any(k in msg for k in _CONTEXT_KEYWORDS)
            else ErrorCategory.BAD_REQUEST
        )
    elif isinstance(exc, _openai.InternalServerError):
        category = ErrorCategory.UNAVAILABLE
    else:
        category = ErrorCategory.UNKNOWN
    return ProviderError(f"OpenAI({model}): {exc}", category, original=exc)


class OpenAIProvider(ModelProvider):
    """ModelProvider backed by the OpenAI API (direct, not Azure).

    supports_vision=True reflects the model's capability. However, config.get_vision_provider()
    currently only routes to AzureProvider — OpenAI cannot be selected as the vision provider
    via VISION_PROVIDER env var yet. synthesize_vision() is implemented for future use.
    """

    supports_vision: bool = True

    def __init__(self, model: str) -> None:
        self.model = model
        self._client = _openai.OpenAI(api_key=config.OPENAI_API_KEY)

    def synthesize(self, system: str, user: str) -> str:
        """Send a system + user message pair and return the model response."""
        from providers._retry import call_with_retry

        def _call() -> str:
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                )
                return response.choices[0].message.content or ""
            except ProviderError:
                raise
            except Exception as exc:
                logger.error("OpenAIProvider.synthesize error (model=%s): %s", self.model, exc)
                raise _normalize(exc, self.model) from exc

        return call_with_retry(_call, context=f"model={self.model}")

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
    ) -> str:
        """Send a message with an inline image using the vision content-array format."""
        from providers._retry import call_with_retry

        def _call() -> str:
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": [
                            {"type": "text", "text": user},
                            {"type": "image_url", "image_url": {
                                "url": f"data:{mime_type};base64,{image_b64}",
                                "detail": "low",
                            }},
                        ]},
                    ],
                )
                return response.choices[0].message.content or ""
            except ProviderError:
                raise
            except Exception as exc:
                logger.error("OpenAIProvider.synthesize_vision error (model=%s): %s", self.model, exc)
                raise _normalize(exc, self.model) from exc

        return call_with_retry(_call, context=f"model={self.model}")
