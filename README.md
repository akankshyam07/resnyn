# resnyn

`resnyn` is a local MCP server that researches a topic and writes a document.

You give it a prompt. It can:

- search the web with Tavily
- read web pages with Firecrawl
- summarize YouTube videos when useful
- use a model for planning, gap checks, synthesis, and writing
- run evidence-first gap detection and follow-up searches before final synthesis
- preserve unresolved evidence gaps as open questions instead of filling them with guesses
- generate claim-level citations from consulted sources
- sanitize source URLs before returning or storing them
- report token usage and estimated model cost when rates are known
- preview a research plan before spending on a full run
- diagnose provider, search, memory, and output configuration with `doctor`
- save past research in local memory
- write Markdown, Word, PDF, or Notion output

## Interesting Features

### Evidence-first research loop

Resnyn does not jump straight from a prompt to a polished answer. It first collects
external evidence, deep-reads promising sources, and asks a cheaper planning model to
identify missing context. Follow-up searches run until the selected depth is reached or
the research looks complete.

### Gap-aware synthesis

If the loop still has unanswered questions, those gaps are carried into the final
document as open questions. The synthesizer is instructed not to silently fill missing
facts with model-only background knowledge.

### Citation-aware output

The synthesizer returns claim-level citations that must point to URLs from the collected
source list. The writer appends a deterministic Citations section when citations are
available, and citations with hallucinated URLs are dropped.

### Provider-neutral models

Use Azure OpenAI or any OpenAI-compatible endpoint through the `custom` provider. That
covers hosted APIs such as OpenAI-compatible gateways and local servers such as Ollama,
vLLM, or LM Studio.

### Run preview and health checks

Use `preview_research_plan` to see the inferred document type, planned web/video
queries, and depth estimates before running full research. Use `doctor` to validate
provider credentials, search keys, memory, and output directory setup.

### Usage and warning visibility

Responses include loop count, document type used, token usage, estimated cost when the
model is in the known-rate table, and non-fatal warnings such as failed section
generation, failed deep reads, PDF fallback, or partial Notion append failures.

### Local memory

Past research is stored in local ChromaDB memory so later runs can reuse relevant
context. Full outputs are stored as sidecar JSON files because ChromaDB metadata has
size limits.

## Current Status

This project is provider-neutral for text generation. Two providers ship in the repo:

- **Azure OpenAI** (`azure`)
- **Any OpenAI-compatible endpoint** (`custom`) — OpenAI, OpenRouter, Groq, Together, DeepSeek, or a local server (Ollama, vLLM, LM Studio), selected by `CUSTOM_BASE_URL`

Video frame annotation supports both `azure` and `custom`. Anything that isn't
OpenAI-compatible (e.g. Anthropic's native API) can be added as a provider — see
[guides/PROVIDERS.md](guides/PROVIDERS.md).

## Requirements

- Python 3.11+
- `ffmpeg` for video frame extraction
- Graphviz for diagrams
- LibreOffice only if you want PDF export

Install dependencies:

```bash
pip install -r requirements.txt
```

## Setup

Copy the example environment file:

```bash
cp .env.example .env
```

Fill in the keys for the provider you want to use.

The research tools also need:

```env
TAVILY_API_KEY=
FIRECRAWL_API_KEY=
YOUTUBE_API_KEY=
```

## Model Providers

Choose one text provider:

```env
MODEL_PROVIDER=azure
```

Supported values:

| Provider | Required env vars |
|---|---|
| `azure` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_NANO_DEPLOYMENT`, `AZURE_SMART_DEPLOYMENT` |
| `custom` | `CUSTOM_BASE_URL`, `CUSTOM_API_KEY`, `CUSTOM_PLANNING_MODEL`, `CUSTOM_WRITING_MODEL` |

Each provider uses two models: a **planning** model (cheap/fast — queries, gap detection)
and a **writing** model (stronger — synthesis, document writing). See
[guides/PROVIDERS.md](guides/PROVIDERS.md) for model suggestions and the full list of
OpenAI-compatible endpoints.

For video frame annotation:

```env
VISION_PROVIDER=azure    # or: custom
```

- `azure` → `AZURE_VISION_DEPLOYMENT` (falls back to `AZURE_SMART_DEPLOYMENT` if empty)
- `custom` → `CUSTOM_VISION_MODEL` (falls back to `CUSTOM_WRITING_MODEL` if empty)

## Quick Setup

1. `pip install -r requirements.txt`
2. `cp .env.example .env` — fill in your model provider key + Tavily + Firecrawl
3. `python server.py`
4. Add to your MCP client config (see below)

See [guides/SETUP.md](guides/SETUP.md) for per-provider `.env` examples and the full walkthrough.

## Run The Server

```bash
python server.py
```

## MCP Client Setup

Claude Code:

```json
{
  "mcpServers": {
    "resnyn": {
      "command": "python3",
      "args": ["/absolute/path/to/resnyn/server.py"]
    }
  }
}
```

Codex:

```toml
[mcp_servers.resnyn]
command = "python3"
args = ["/absolute/path/to/resnyn/server.py"]
```

## Usage

Once the server is running and your client is connected, ask your agent:

```
Research RAG architecture patterns and write an architecture doc
```

```
Research LLM fine-tuning approaches and write a PRD
```

```
Research pgvector vs Pinecone and write a comparison
```

Use `depth=quick` for your first run — faster and cheaper. Output files appear in `outputs/`.

## Tools

### `research_and_write`

Runs the full research pipeline and writes a document.

Inputs:

| Name | Default | Notes |
|---|---|---|
| `prompt` | required | Topic or question to research |
| `depth` | `deep` | `quick`, `deep`, or `exhaustive` |
| `doc_type` | inferred/default | `research`, `prd`, `architecture`, `security`, `frontend_spec`, or `feature_ticket` |
| `output_format` | `docx` | `md`, `docx`, or `pdf` |
| `output_destination` | `file` | `file` or `notion` |
| `notion_parent_id` | none | Required only for Notion output |

Returns:

```python
{
    "output_path": "...",      # absolute file path or Notion page URL
    "summary": "...",          # 2-3 sentence TL;DR
    "sources_count": 0,        # number of sources consulted
    "diagram_path": "...",     # absolute PNG path, or "" if no diagram
    "loops_run": 1,            # number of research iterations completed
    "doc_type_used": "research",
    "usage": {
        "planning_tokens": 0,
        "writing_tokens": 0,
        "vision_tokens": 0,
        "total_tokens": 0,
        "estimated_cost_usd": None,
        "cost_note": "..."
    },
    "warnings": []             # non-fatal issues (failed sections, PDF fallback, etc.)
}
```

### `doctor`

Validates local configuration before a research run.

Checks:

- planning and writing provider setup
- optional vision provider setup
- Tavily, Firecrawl, and YouTube keys
- local memory
- output directory

### `preview_research_plan`

Runs only the planner. Use it to inspect the inferred document type, initial search
queries, video-search decision, focus areas, and rough depth estimates before running
the full pipeline.

### `get_research_history`

Returns recent saved research runs from local memory.

Input:

| Name | Default | Notes |
|---|---|---|
| `n` | `10` | Number of recent entries to return |

## Depth

| Depth | Loops |
|---|---|
| `quick` | 1 |
| `deep` | 3 |
| `exhaustive` | 5 |

Use `quick` for tests.

## Output And Memory

Generated files go to:

```text
outputs/
```

Local research memory goes to:

```text
memory/db/
```

Both are ignored by git.

## Notes

- `.env` is ignored by git. Do not commit secrets.
- `CLAUDE.md` and `.claude/` are ignored because they are local Claude-specific files.
- PDF export requires LibreOffice. If LibreOffice is missing, the code falls back to Word output.
- Notion output requires `NOTION_API_KEY` and a parent page ID.

## Security

- **Evidence-first synthesis.** The research loop collects external evidence before
  synthesis. Gap detection generates follow-up search queries; unresolved gaps are
  carried into open questions instead of being silently filled by model-only facts.
- **Untrusted web content.** Search results, scraped pages, and video transcripts are
  third-party data. Before they reach a model they are stripped of common injection
  control tokens and wrapped in `<untrusted_source>` tags, and every prompt instructs the
  model to treat that content as data only. This reduces but does not eliminate
  prompt-injection risk — review generated documents before acting on them.
- **Memory is plaintext.** `memory/db/` stores research topics and outputs unencrypted.
  The directory and its sidecar files are created with owner-only permissions (`0700`/
  `0600`), but for sensitive material rely on full-disk encryption (FileVault / LUKS).
- **Local trust model.** The MCP server runs locally with no authentication and no rate
  limiting. `exhaustive` depth can cost ~$0.25 per run — only expose the server to clients
  you trust.
