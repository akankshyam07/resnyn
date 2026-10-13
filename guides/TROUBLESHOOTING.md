# Troubleshooting

## First Check

Run the `doctor` MCP tool first. It reports on optional search keys, memory, the
output directory, and which optional extras are installed. resnyn makes no model calls, so there are no model checks.

## Server Does Not Start

Check that the package is installed and the entry point runs:

```bash
pip install -e .
resnyn-mcp          # or: python -m resnyn
```

If your MCP client reports `resnyn-mcp` as not found, point it at the full path inside
your virtualenv (`/path/to/venv/bin/resnyn-mcp`).

Check that `.env` exists:

```bash
cp .env.example .env
```

## A Tool Says It Needs `pip install 'resnyn[...]'`

The core install leaves out optional dependencies. Install the extra named in the error,
for example `pip install -e ".[search]"`, or everything with `pip install -e ".[all]"`.
Without the `memory` extra, `doctor` reports memory as skipped and
`get_research_history` returns an empty list; that is expected.

## `research_and_write` Or `preview_research_plan` Is Missing

These v0.1 tools called models from inside the server and were removed in roadmap
phase 1. Their research loop returns as the `iterative` playbook in phase 3; see
[ROADMAP.md](../ROADMAP.md).

## Search Or Deep Read Fails

Check:

```env
TAVILY_API_KEY=
FIRECRAWL_API_KEY=
```

Tavily failures affect search. Firecrawl failures affect deep page reads. Both need the
`search` extra, and both services have free tiers.

## YouTube Fails

Check:

```env
YOUTUBE_API_KEY=
```

Needs the `video` extra. Some videos have transcripts disabled. Fetching those raises a `RuntimeError`.

## Video Frame Extraction Fails

Install `ffmpeg`.

Also make sure `yt-dlp` is installed (`pip install -e ".[video]"`).

Frame extraction failure should not prevent transcript fetching.

## Diagram Fails

Install the `diagrams` extra and Graphviz.

The Python package `graphviz` is not enough by itself; the system `dot` command must also be available.

## PDF Output Becomes DOCX

PDF export requires LibreOffice and the `docx` extra.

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

Also check logs from `src/resnyn/tools/write_document.py`.

## Memory Problems

Memory needs the `memory` extra and is stored under:

```env
MEMORY_DIR=./memory/db
```

If memory is corrupt during local development, move the directory aside and rerun. Do not commit `memory/db/`.
