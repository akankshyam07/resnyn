"""Tests for provider error normalization and ProviderError behavior."""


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


# ── OpenAI error normalization ────────────────────────────────────────────────

def test_openai_normalize_auth_error():
    import openai as _openai

    from providers.openai import _normalize

    mock_exc = _openai.AuthenticationError.__new__(_openai.AuthenticationError)
    mock_exc.args = ("invalid key",)
    err = _normalize(mock_exc, "gpt-4.1-nano")
    assert err.category == ErrorCategory.AUTH


def test_openai_normalize_rate_limit():
    import openai as _openai

    from providers.openai import _normalize

    mock_exc = _openai.RateLimitError.__new__(_openai.RateLimitError)
    mock_exc.args = ("rate limited",)
    err = _normalize(mock_exc, "gpt-4.1-nano")
    assert err.category == ErrorCategory.RATE_LIMIT


# ── Anthropic error normalization ─────────────────────────────────────────────

def test_anthropic_normalize_auth_error():
    import anthropic as _anthropic

    from providers.anthropic import _normalize

    mock_exc = _anthropic.AuthenticationError.__new__(_anthropic.AuthenticationError)
    mock_exc.args = ("invalid key",)
    err = _normalize(mock_exc, "claude-haiku-4-5")
    assert err.category == ErrorCategory.AUTH


def test_anthropic_normalize_rate_limit():
    import anthropic as _anthropic

    from providers.anthropic import _normalize

    mock_exc = _anthropic.RateLimitError.__new__(_anthropic.RateLimitError)
    mock_exc.args = ("rate limited",)
    err = _normalize(mock_exc, "claude-haiku-4-5")
    assert err.category == ErrorCategory.RATE_LIMIT
    assert err.is_transient


def test_anthropic_normalize_timeout():
    import anthropic as _anthropic

    from providers.anthropic import _normalize

    mock_exc = _anthropic.APITimeoutError.__new__(_anthropic.APITimeoutError)
    mock_exc.args = ("timed out",)
    err = _normalize(mock_exc, "claude-haiku-4-5")
    assert err.category == ErrorCategory.TIMEOUT


# ── supports_vision flag ──────────────────────────────────────────────────────

def test_base_provider_supports_vision_is_false():
    from providers.base import ModelProvider
    assert ModelProvider.supports_vision is False


def test_azure_provider_supports_vision():
    from providers.azure import AzureProvider
    assert AzureProvider.supports_vision is True


def test_openai_provider_supports_vision():
    from providers.openai import OpenAIProvider
    assert OpenAIProvider.supports_vision is True


def test_anthropic_provider_supports_vision():
    from providers.anthropic import AnthropicProvider
    assert AnthropicProvider.supports_vision is True
