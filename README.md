# research-mcp

`research-mcp` is a local MCP server that researches a topic and writes a document.

You give it a prompt. It can:

- search the web with Tavily
- read web pages with Firecrawl
- summarize YouTube videos when useful
- use a model for planning, gap checks, synthesis, and writing
- save past research in local memory
- write Markdown, Word, PDF, or Notion output

## Current Status

This project currently has built-in text providers for:

- Azure OpenAI
- OpenAI API
- Anthropic

Video frame annotation currently uses Azure vision only.

The project is moving toward a more provider-neutral setup, but the current code still uses these built-in provider paths.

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

Supported values today:

| Provider | Required env vars |
|---|---|
| `azure` | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_NANO_DEPLOYMENT`, `AZURE_SMART_DEPLOYMENT` |
| `openai` | `OPENAI_API_KEY`, `OPENAI_NANO_MODEL`, `OPENAI_SMART_MODEL` |
| `anthropic` | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` |

For video frame annotation, the current code supports:

```env
VISION_PROVIDER=azure
```

with:

```env
AZURE_VISION_DEPLOYMENT=
```

If `AZURE_VISION_DEPLOYMENT` is empty, the code falls back to `AZURE_SMART_DEPLOYMENT`.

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
    "research-mcp": {
      "command": "python3",
      "args": ["/absolute/path/to/research-mcp/server.py"]
    }
  }
}
```

Codex:

```toml
[mcp_servers.research-mcp]
command = "python3"
args = ["/absolute/path/to/research-mcp/server.py"]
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
    "warnings": []             # non-fatal issues (failed sections, PDF fallback, etc.)
}
```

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
