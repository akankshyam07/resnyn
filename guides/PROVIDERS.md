# Providers

`resnyn` talks to language models through a small interface. The rest of the
pipeline only ever calls provider factory functions from `config.py` — it never imports
a vendor SDK directly. That keeps the tool provider-agnostic: swapping models is a
config change, not a code change.

## Model Roles

The pipeline uses three roles. The role names describe the *job*, not a specific model.

| Role | What it does in the pipeline | What it should be good at |
|---|---|---|
| **Planning** | Generates search queries, detects gaps, writes follow-up queries, extracts the diagram component map. All structured-JSON decision work. | Cheap, fast, reliable JSON. Reasoning matters less; it just needs to follow instructions and return valid JSON every time. |
| **Writing** | Direct expert-knowledge dumps, final synthesis, document section writing, video summaries. The actual content. | Strong synthesis, accurate domain knowledge, quality long-form writing, a large output budget. This is where document quality is won. |
| **Vision** | Annotates video frames (screenshots). Only runs if a video is summarized. | Multimodal image input. Skip entirely if you don't summarize video. |

Splitting planning from writing saves money — you don't pay premium rates for mechanical
query generation.

## Bundled Providers

Two providers ship in the repo:

| `MODEL_PROVIDER` | File | Use it for |
|---|---|---|
| `azure` | `providers/azure.py` | Azure OpenAI deployments |
| `custom` | `providers/custom.py` | **Any OpenAI-compatible endpoint** |

`VISION_PROVIDER` accepts the same two values (`azure` or `custom`). Use whichever
matches your text provider, or leave it as `azure`.

### `custom` — bring your own endpoint

The `custom` provider is a thin wrapper over the OpenAI chat-completions API with a
configurable `base_url`. That one provider covers a huge range of services — anything
that speaks the OpenAI API:

| Service | `CUSTOM_BASE_URL` |
|---|---|
| OpenAI | `https://api.openai.com/v1` |
| OpenRouter | `https://openrouter.ai/api/v1` |
| Together | `https://api.together.xyz/v1` |
| Groq | `https://api.groq.com/openai/v1` |
| DeepSeek | `https://api.deepseek.com/v1` |
| Ollama (local) | `http://localhost:11434/v1` |
| vLLM / LM Studio (local) | your server's `/v1` URL |

Configure it with:

```env
MODEL_PROVIDER=custom
VISION_PROVIDER=custom            # optional; only if you summarize video

CUSTOM_BASE_URL=https://openrouter.ai/api/v1
CUSTOM_API_KEY=your_key           # may be left blank for local servers like Ollama
CUSTOM_PLANNING_MODEL=...         # cheap/fast model
CUSTOM_WRITING_MODEL=...          # stronger model
CUSTOM_VISION_MODEL=...           # optional; falls back to CUSTOM_WRITING_MODEL
```

Suggested model qualities:

- **Planning model** — cheap, fast, reliable at JSON (e.g. a "mini"/"nano"/"flash"/"haiku"-class model).
- **Writing model** — stronger synthesis and long-form writing (e.g. a flagship or mid-tier model).
- **Vision model** — only needed for video frame annotation; must accept image input.

> **Note:** the `custom` provider assumes an **OpenAI-compatible** API. Anthropic's native
> API is *not* OpenAI-compatible, so to use Claude, route it through an OpenAI-compatible
> gateway (e.g. OpenRouter) or Amazon Bedrock's OpenAI-compatible endpoint.

## Required Interface

Every provider implements:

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

`synthesize_vision` is optional — the base class falls back to text-only. Providers that
support images set `supports_vision = True`.

## Provider Errors And Retries

SDK errors are normalized into `ProviderError` with categories:

- `auth`
- `rate_limit`
- `timeout`
- `context_length`
- `bad_request`
- `unavailable`
- `unknown`

Transient errors (`rate_limit`, `timeout`, `unavailable`) are retried by
`providers/_retry.py`. Auth, bad request, and context length are not retried.

## Adding Your Own Provider

If your service is **OpenAI-compatible**, you don't need new code — just use `custom`
with the right `CUSTOM_BASE_URL`.

If your service has a **different API shape** (a native non-OpenAI API), add a provider:

1. Copy `providers/custom.py` as a template to `providers/<name>.py`.
2. Implement `synthesize` (and `synthesize_vision` if it supports images).
3. Normalize the SDK's exceptions into `ProviderError` (see the `_normalize` helper).
4. Add any required env vars to `config.py`.
5. Register `<name>` in `get_nano_provider()`, `get_smart_provider()`, and
   (if relevant) `get_vision_provider()`, and add it to `_SUPPORTED_PROVIDERS`.
6. Add tests for the error normalization.

Setting `MODEL_PROVIDER` to a value that isn't registered fails fast with a message
pointing back to this guide.
