"""Generic OpenAI-compatible provider — bring your own endpoint.


This single provider works with any service that speaks the OpenAI chat-completions
API: OpenAI itself, OpenRouter, Together, Groq, DeepSeek, Fireworks, and local servers
such as Ollama, vLLM, and LM Studio. Point CUSTOM_BASE_URL at the endpoint, set
CUSTOM_API_KEY, and choose model names — no provider-specific code required.

See guides/PROVIDERS.md for configuration and a list of tested endpoints.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import openai as _openai

import config
from providers.base import ModelProvider
from providers.errors import ErrorCategory, ProviderError

if TYPE_CHECKING:
    from agent.schemas import RunUsage

logger = logging.getLogger(__name__)

_CONTEXT_KEYWORDS = ("context", "token", "length", "maximum")

# Some local servers (e.g. Ollama) ignore the API key but the SDK still requires a
# non-empty string, so fall back to a harmless placeholder when none is configured.
_NO_KEY_PLACEHOLDER = "not-needed"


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
    return ProviderError(f"Custom({model}): {exc}", category, original=exc)


class CustomProvider(ModelProvider):
    """ModelProvider backed by any OpenAI-compatible endpoint.

    Reads CUSTOM_BASE_URL and CUSTOM_API_KEY from config. The model name is supplied
    per role by the config factory (planning vs writing vs vision).
    """

    supports_vision: bool = True

    def __init__(self, model: str) -> None:
        self.model = model
        self._client = _openai.OpenAI(
            api_key=config.CUSTOM_API_KEY or _NO_KEY_PLACEHOLDER,
            base_url=config.CUSTOM_BASE_URL,
        )

    def synthesize(
        self,
        system: str,
        user: str,
        *,
        usage: RunUsage | None = None,
        role: str = "writing",
    ) -> str:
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
                if usage is not None and response.usage:
                    usage.add(
                        role,
                        response.usage.prompt_tokens,
                        response.usage.completion_tokens,
                        model=self.model,
                    )
                return response.choices[0].message.content or ""
            except ProviderError:
                raise
            except Exception as exc:
                logger.error("CustomProvider.synthesize error (model=%s): %s", self.model, exc)
                raise _normalize(exc, self.model) from exc

        return call_with_retry(_call, context=f"model={self.model}")

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
        *,
        usage: RunUsage | None = None,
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
                if usage is not None and response.usage:
                    usage.add(
                        "vision",
                        response.usage.prompt_tokens,
                        response.usage.completion_tokens,
                        model=self.model,
                    )
                return response.choices[0].message.content or ""
            except ProviderError:
                raise
            except Exception as exc:
                logger.error(
                    "CustomProvider.synthesize_vision error (model=%s): %s", self.model, exc
                )
                raise _normalize(exc, self.model) from exc

        return call_with_retry(_call, context=f"model={self.model}")
