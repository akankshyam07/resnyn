# Troubleshooting

## First Check

Run the `doctor` MCP tool first. It reports on search keys, memory and the output
directory. It also still reports on the v0.1 model providers; with no model keys set
(the intended setup), those checks show errors, which is expected. See
[PROVIDERS.md](./PROVIDERS.md).

## Server Does Not Start

Check that dependencies are installed:

```bash
pip install -r requirements.txt
```

Check that `.env` exists:

```bash
cp .env.example .env
```

## Model-Backed Tools Fail With A Configuration Error

`research_and_write` and `preview_research_plan` are v0.1 tools that call models from
inside the server. They need model keys, which are no longer part of the setup, so
they stop with a configuration error before any paid call. This is intended. They're
being removed; see [PROVIDERS.md](./PROVIDERS.md) and [ROADMAP.md](../ROADMAP.md).

## Provider Errors

Provider errors are normalized into categories:

- `auth`: check API key and permissions
- `rate_limit`: wait or reduce usage
- `timeout`: retry later or check network
- `context_length`: use a model with larger context or reduce input
- `bad_request`: check model name and request format
- `unavailable`: provider service may be down

Transient errors are retried automatically.

If the run succeeds but something was degraded, check the `warnings` field in the MCP response.

## Invalid Request Values

`server.py` validates these inputs before running research:

- `depth`: `quick`, `deep`, or `exhaustive`
- `output_format`: `md`, `docx`, or `pdf`
- `output_destination`: `file` or `notion`
- `doc_type`: `research`, `prd`, `architecture`, `security`, `frontend_spec`, or `feature_ticket`

Notion is an output destination, not an output format.

## Invalid JSON From Model

Planner, gap detection, synthesis, and video summary all expect JSON from model calls.

If JSON parsing fails:

- check provider quality for structured output
- use a stronger model for the role
- inspect logs for the failing phase

## Search Or Deep Read Fails

Check:

```env
TAVILY_API_KEY=
FIRECRAWL_API_KEY=
```

Tavily failures affect search. Firecrawl failures affect deep page reads.

## YouTube Fails

Check:

```env
YOUTUBE_API_KEY=
```

Some videos have transcripts disabled. Those videos cannot be summarized through transcript-based flow.

## Video Frame Extraction Fails

Install `ffmpeg`.

Also make sure `yt-dlp` is installed from `requirements.txt`.

Frame extraction failure should not prevent transcript summarization.

## Diagram Fails

Install Graphviz.

The Python package `graphviz` is not enough by itself; the system `dot` command must also be available.

## PDF Output Becomes DOCX

PDF export requires LibreOffice.

If LibreOffice is missing or conversion fails, the writer can fall back to Word output and report a warning.

## Notion Output Fails

Set:

```env
NOTION_API_KEY=
```

Also provide `notion_parent_id` or `NOTION_PARENT_ID`.

The integration must have access to the target parent page.

## No Output File

Check:

```env
DEFAULT_OUTPUT_DIR=./outputs
```

Also check logs from `tools/write_document.py`.

## Memory Problems

Memory is stored under:

```env
MEMORY_DIR=./memory/db
```

If memory is corrupt during local development, move the directory aside and rerun. Do not commit `memory/db/`.
