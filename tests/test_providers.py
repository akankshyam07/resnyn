"""Tests for provider error normalization and ProviderError behavior."""

import pytest

from providers.errors import ErrorCategory, ProviderError

# ── ProviderError ─────────────────────────────────────────────────────────────

def test_provider_error_is_transient_rate_limit():
    err = ProviderError("too many requests", ErrorCategory.RATE_LIMIT)
    assert err.is_transient is True


def test_provider_error_is_transient_timeout():
    err = ProviderError("timed out", ErrorCategory.TIMEOUT)
    assert err.is_transient is True


def test_provider_error_is_transient_unavailable():
    err = ProviderError("service down", ErrorCategory.UNAVAILABLE)
    assert err.is_transient is True


def test_provider_error_not_transient_auth():
    err = ProviderError("bad key", ErrorCategory.AUTH)
    assert err.is_transient is False


def test_provider_error_not_transient_bad_request():
    err = ProviderError("bad request", ErrorCategory.BAD_REQUEST)
    assert err.is_transient is False


def test_provider_error_not_transient_context_length():
    err = ProviderError("context too long", ErrorCategory.CONTEXT_LENGTH)
    assert err.is_transient is False


def test_provider_error_not_transient_unknown():
    err = ProviderError("???", ErrorCategory.UNKNOWN)
    assert err.is_transient is False


def test_provider_error_stores_original():
    original = ValueError("original cause")
    err = ProviderError("wrapped", ErrorCategory.AUTH, original=original)
    assert err.original is original


def test_provider_error_str():
    err = ProviderError("something went wrong", ErrorCategory.RATE_LIMIT)
    assert "something went wrong" in str(err)


# ── Azure error normalization ─────────────────────────────────────────────────

def test_azure_normalize_auth_error():
    import openai as _openai

    from providers.azure import _normalize

    mock_exc = _openai.AuthenticationError.__new__(_openai.AuthenticationError)
    mock_exc.args = ("invalid key",)
    err = _normalize(mock_exc, "my-deployment")
    assert err.category == ErrorCategory.AUTH
    assert "my-deployment" in str(err)


def test_azure_normalize_rate_limit():
    import openai as _openai

    from providers.azure import _normalize

    mock_exc = _openai.RateLimitError.__new__(_openai.RateLimitError)
    mock_exc.args = ("rate limited",)
    err = _normalize(mock_exc, "dep")
    assert err.category == ErrorCategory.RATE_LIMIT
    assert err.is_transient


def test_azure_normalize_context_length():
    import openai as _openai

    from providers.azure import _normalize

    mock_exc = _openai.BadRequestError.__new__(_openai.BadRequestError)
    mock_exc.args = ("This model's maximum context length is 128000 tokens",)
    err = _normalize(mock_exc, "dep")
    assert err.category == ErrorCategory.CONTEXT_LENGTH


def test_azure_normalize_bad_request():
    import openai as _openai

    from providers.azure import _normalize

    mock_exc = _openai.BadRequestError.__new__(_openai.BadRequestError)
    mock_exc.args = ("content policy violation",)
    err = _normalize(mock_exc, "dep")
    assert err.category == ErrorCategory.BAD_REQUEST


def test_azure_normalize_timeout():
    import openai as _openai

    from providers.azure import _normalize

    mock_exc = _openai.APITimeoutError.__new__(_openai.APITimeoutError)
    mock_exc.args = ("timed out",)
    err = _normalize(mock_exc, "dep")
    assert err.category == ErrorCategory.TIMEOUT
    assert err.is_transient


def test_azure_normalize_unknown():
    from providers.azure import _normalize

    err = _normalize(RuntimeError("unexpected"), "dep")
    assert err.category == ErrorCategory.UNKNOWN


# ── Custom (OpenAI-compatible) error normalization ────────────────────────────

def test_custom_normalize_auth_error():
    import openai as _openai

    from providers.custom import _normalize

    mock_exc = _openai.AuthenticationError.__new__(_openai.AuthenticationError)
    mock_exc.args = ("invalid key",)
    err = _normalize(mock_exc, "my-model")
    assert err.category == ErrorCategory.AUTH
    assert "my-model" in str(err)


def test_custom_normalize_rate_limit():
    import openai as _openai

    from providers.custom import _normalize

    mock_exc = _openai.RateLimitError.__new__(_openai.RateLimitError)
    mock_exc.args = ("rate limited",)
    err = _normalize(mock_exc, "my-model")
    assert err.category == ErrorCategory.RATE_LIMIT
    assert err.is_transient


def test_custom_normalize_context_length():
    import openai as _openai

    from providers.custom import _normalize

    mock_exc = _openai.BadRequestError.__new__(_openai.BadRequestError)
    mock_exc.args = ("This model's maximum context length is 8192 tokens",)
    err = _normalize(mock_exc, "my-model")
    assert err.category == ErrorCategory.CONTEXT_LENGTH


def test_custom_normalize_timeout():
    import openai as _openai

    from providers.custom import _normalize

    mock_exc = _openai.APITimeoutError.__new__(_openai.APITimeoutError)
    mock_exc.args = ("timed out",)
    err = _normalize(mock_exc, "my-model")
    assert err.category == ErrorCategory.TIMEOUT
    assert err.is_transient


# ── supports_vision flag ──────────────────────────────────────────────────────

def test_base_provider_supports_vision_is_false():
    from providers.base import ModelProvider
    assert ModelProvider.supports_vision is False


def test_azure_provider_supports_vision():
    from providers.azure import AzureProvider
    assert AzureProvider.supports_vision is True


def test_custom_provider_supports_vision():
    from providers.custom import CustomProvider
    assert CustomProvider.supports_vision is True


# ── config provider selection ─────────────────────────────────────────────────

def test_unknown_model_provider_points_to_guide(monkeypatch):
    import config

    monkeypatch.setattr(config, "MODEL_PROVIDER", "anthropic")
    with pytest.raises(ValueError) as exc:
        config.get_nano_provider()
    assert "guides/PROVIDERS.md" in str(exc.value)


def test_unknown_vision_provider_points_to_guide(monkeypatch):
    import config

    monkeypatch.setattr(config, "VISION_PROVIDER", "openai")
    with pytest.raises(ValueError) as exc:
        config.get_vision_provider()
    assert "guides/PROVIDERS.md" in str(exc.value)
