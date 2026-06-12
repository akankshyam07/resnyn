# Providers

`research-mcp` uses model providers through a small interface. The rest of the pipeline calls provider factory functions from `config.py`.

## Model Roles

The app uses three model roles:

| Role | Purpose |
|---|---|
| Nano/planning provider | planning, query generation, gap detection, JSON-heavy tasks |
| Smart/writing provider | synthesis, direct model knowledge, document section writing |
| Vision provider | optional video frame annotation |

The role names do not mean a specific model is required. They describe the kind of model needed.

## Current Built-In Providers

Current text providers:

| `MODEL_PROVIDER` | Provider file | Notes |
|---|---|---|
| `azure` | `providers/azure.py` | Uses Azure OpenAI deployments |
| `openai` | `providers/openai.py` | Uses the OpenAI API |
| `anthropic` | `providers/anthropic.py` | Uses the Anthropic API |

Current vision provider selection:

| `VISION_PROVIDER` | Notes |
|---|---|
| `azure` | Current supported value in `config.py` |

Even though OpenAI and Anthropic provider classes implement `synthesize_vision`, the current `config.py` vision factory only selects Azure.

## Required Interface

Every provider must implement:

```python
class ModelProvider:
    def synthesize(self, system: str, user: str) -> str:
        ...

    def synthesize_vision(
        self,
        system: str,
        user: str,
        image_b64: str,
        mime_type: str = "image/jpeg",
    ) -> str:
        ...
```

`synthesize_vision` is optional behavior. The base class falls back to text-only behavior.

Providers can also set:

```python
supports_vision = True
```

## Provider Errors And Retries

Provider SDK errors are normalized into `ProviderError` with categories:

- `auth`
- `rate_limit`
- `timeout`
- `context_length`
- `bad_request`
- `unavailable`
- `unknown`

Transient errors are retried by `providers/_retry.py`:

- rate limits
- timeouts
- unavailable service errors

Auth, bad request, and context length errors are not retried.

## Adding Another Provider

Arbitrary new providers are not plug-and-play today.

To add a provider with a different API shape, a coding agent or developer needs to:

1. Add a provider adapter implementing `ModelProvider`.
2. Normalize provider-specific SDK errors into `ProviderError`.
3. Add config/env vars for required credentials and model names.
4. Add the provider to `config.get_nano_provider()` and `config.get_smart_provider()`.
5. Add tests for provider error normalization and factory behavior.

Providers with OpenAI-compatible APIs may be easier to support, but the current `OpenAIProvider` does not expose a configurable `base_url`.

## Suggested Model Qualities

Use a planning model that is:

- cheap
- fast
- reliable at JSON

Use a writing model that is:

- stronger at synthesis
- good at long-form writing
- able to handle larger context

Use a vision model only if video frame annotation matters for your use case.

