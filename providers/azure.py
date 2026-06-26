"""Azure OpenAI provider — wraps openai.AzureOpenAI for any deployment."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import openai as _openai
from openai import AzureOpenAI

import config
from providers.base import ModelProvider
from providers.errors import ErrorCategory, ProviderError

if TYPE_CHECKING:
    from agent.schemas import RunUsage

logger = logging.getLogger(__name__)

_CONTEXT_KEYWORDS = ("context", "token", "length", "maximum")


def _normalize(exc: Exception, label: str) -> ProviderError:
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
    return ProviderError(f"Azure({label}): {exc}", category, original=exc)


class AzureProvider(ModelProvider):
    """Chat completions via Azure OpenAI for a named deployment.

    Currently the only provider routable via config.get_vision_provider(). Set
    AZURE_VISION_DEPLOYMENT to a vision-capable model; falls back to AZURE_SMART_DEPLOYMENT.
    """

    supports_vision: bool = True

    def __init__(self, deployment: str) -> None:
        self.deployment = deployment
        self._client = AzureOpenAI(
            azure_endpoint=config.AZURE_ENDPOINT,
            api_key=config.AZURE_API_KEY,
            api_version=config.AZURE_API_VERSION,
        )

    def synthesize(
        self,
        system: str,
        user: str,
        *,
        usage: RunUsage | None = None,
        role: str = "writing",
    ) -> str:
        """Call the deployment with system + user messages, return response text."""
        logger.debug("AzureProvider.synthesize deployment=%s", self.deployment)
        from providers._retry import call_with_retry

        def _call() -> str:
            try:
                response = self._client.chat.completions.create(
                    model=self.deployment,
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
                        model=self.deployment,
                    )
                return response.choices[0].message.content or ""
            except ProviderError:
                raise
            except Exception as exc:
                logger.error("AzureProvider error (deployment=%s): %s", self.deployment, exc)
                raise _normalize(exc, self.deployment) from exc

        return call_with_retry(_call, context=f"deployment={self.deployment}")

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
        *,
        usage: RunUsage | None = None,
    ) -> str:
        """Call the deployment with a text + image message, return response text."""
        logger.debug("AzureProvider.synthesize_vision deployment=%s", self.deployment)
        from providers._retry import call_with_retry

        def _call() -> str:
            try:
                response = self._client.chat.completions.create(
                    model=self.deployment,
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
                        model=self.deployment,
                    )
                return response.choices[0].message.content or ""
            except ProviderError:
                raise
            except Exception as exc:
                logger.error(
                    "AzureProvider.synthesize_vision error (deployment=%s): %s",
                    self.deployment, exc,
                )
                raise _normalize(exc, self.deployment) from exc

        return call_with_retry(_call, context=f"deployment={self.deployment}")
